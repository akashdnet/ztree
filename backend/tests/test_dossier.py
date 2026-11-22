"""Unit tests for evidence-backed dossier generator and caching (§12.5, T11.6)."""

from datetime import UTC, date, datetime
import uuid
import pytest
from fastapi.testclient import TestClient

from app.core.db import SessionLocal
from app.core.deps import get_current_user, limiter
from app.main import app
from app.models.dossier import DossierCache
from app.models.institution import Institution, PersonInstitution
from app.models.note import Note, NoteMention
from app.models.person import Person
from app.models.relationship import Relationship
from app.models.user import User

client = TestClient(app)


@pytest.fixture(autouse=True)
def clean_db():
    limiter.enabled = False
    test_user = User(id=uuid.uuid4(), username="test_owner", password_hash="test")
    app.dependency_overrides[get_current_user] = lambda: test_user
    from app.graph.store import get_graph_store

    store = get_graph_store()
    store._version = -1
    store._last_check = 0.0

    db = SessionLocal()
    try:
        db.query(DossierCache).delete()
        db.query(NoteMention).delete()
        db.query(Note).delete()
        db.query(PersonInstitution).delete()
        db.query(Institution).delete()
        db.query(Relationship).delete()
        db.query(Person).delete()
        db.query(User).delete()
        db.commit()
    finally:
        db.close()
    yield
    app.dependency_overrides.pop(get_current_user, None)


def test_dossier_structure_and_evidence():
    """Verify that every statement in all 6 sections has evidence (§12.5)."""
    db = SessionLocal()
    try:
        p1 = Person(
            id=uuid.uuid4(),
            full_name="Abul Kashem",
            occupation="Trader",
            para_village="Solia",
            address_detail="Kazirbag, Feni",
            search_text="abul kashem trader",
        )
        p2 = Person(id=uuid.uuid4(), full_name="Karim Ullah", search_text="karim ullah")
        db.add_all([p1, p2])
        db.commit()

        # Add institution
        inst = Institution(id=uuid.uuid4(), name="Feni Traders Association", type="business")
        db.add(inst)
        db.commit()
        pi = PersonInstitution(
            id=uuid.uuid4(),
            person_id=p1.id,
            institution_id=inst.id,
            designation="Secretary",
        )
        db.add(pi)

        # Add relationship
        u, v = (p1.id, p2.id) if p1.id < p2.id else (p2.id, p1.id)
        rel = Relationship(
            id=uuid.uuid4(),
            person_a_id=u,
            person_b_id=v,
            category="social",
            type_code="friend",
            strength=4,
            status="active",
        )
        db.add(rel)

        # Add notes: one urgent, one money, one overdue
        n_urgent = Note(
            id=uuid.uuid4(),
            person_id=p1.id,
            category="general",
            priority="urgent",
            body="Important discussion about warehouse leasing",
            is_resolved=False,
            rank_ts=datetime.now(UTC),
            search_text="warehouse leasing",
        )
        n_money = Note(
            id=uuid.uuid4(),
            person_id=p1.id,
            category="money",
            priority="important",
            body="Lent cash for stock replenishment",
            amount=50000.0,
            money_direction="receivable",
            due_date=date(2025, 1, 1),  # Overdue
            is_resolved=False,
            rank_ts=datetime.now(UTC),
            search_text="lent cash stock",
        )
        db.add_all([n_urgent, n_money])
        db.commit()

        from app.graph.store import get_graph_store
        get_graph_store()._last_check = 0.0

        res = client.get(f"/api/v1/intel/dossier/{p1.id}", headers={"Authorization": "Bearer t"})
        assert res.status_code == 200, res.text
        data = res.json()

        assert data["person_id"] == str(p1.id)
        assert data["person_name"] == "Abul Kashem"
        assert data["from_cache"] is False

        # Verify 6 sections
        section_keys = [s["key"] for s in data["sections"]]
        expected_keys = ["overview", "relationships", "behavior", "notes_highlights", "alerts", "open_followups"]
        assert section_keys == expected_keys

        # Hard Rule: "Statements without evidence are not allowed"
        for sec in data["sections"]:
            assert len(sec["statements"]) > 0, f"Section {sec['key']} has no statements"
            for st in sec["statements"]:
                assert len(st["evidence"]) > 0, f"Statement {st['key']} in {sec['key']} has no evidence!"
                assert st["text_en"], f"Statement {st['key']} missing English text"
                assert st["text_bn"], f"Statement {st['key']} missing Bengali text"

        # Check behavior low-sample
        beh_sec = next(s for s in data["sections"] if s["key"] == "behavior")
        rel_st = next(st for st in beh_sec["statements"] if "reliability" in st["key"])
        assert "Insufficient data" in rel_st["text_en"] or "অপর্যাপ্ত তথ্য" in rel_st["text_bn"]
    finally:
        db.close()


def test_dossier_caching_and_invalidation():
    """Verify dossier cache hits, automatic invalidation on changes, and forced regenerate (§12.5)."""
    db = SessionLocal()
    try:
        person = Person(
            id=uuid.uuid4(),
            full_name="Caching Test Subject",
            search_text="caching subject",
        )
        db.add(person)
        db.commit()

        from app.graph.store import get_graph_store
        get_graph_store()._last_check = 0.0

        # Request 1: Fresh generation -> from_cache = False
        res1 = client.get(f"/api/v1/intel/dossier/{person.id}", headers={"Authorization": "Bearer t"})
        assert res1.status_code == 200
        data1 = res1.json()
        assert data1["from_cache"] is False
        hash1 = data1["input_hash"]
        assert len(hash1) == 40

        # Request 2: Unmodified state -> from_cache = True
        res2 = client.get(f"/api/v1/intel/dossier/{person.id}", headers={"Authorization": "Bearer t"})
        assert res2.status_code == 200
        data2 = res2.json()
        assert data2["from_cache"] is True
        assert data2["input_hash"] == hash1

        # State change: Add a note for this person
        n = Note(
            id=uuid.uuid4(),
            person_id=person.id,
            category="general",
            priority="normal",
            body="New Note added",
            rank_ts=datetime.now(UTC),
            search_text="new note",
        )
        db.add(n)
        db.commit()

        # Request 3: Cache should be invalidated because Note.sync_seq increased
        res3 = client.get(f"/api/v1/intel/dossier/{person.id}", headers={"Authorization": "Bearer t"})
        assert res3.status_code == 200
        data3 = res3.json()
        assert data3["from_cache"] is False, "Cache should have been invalidated by new note"
        assert data3["input_hash"] != hash1

        # Request 4: Force regenerate endpoint
        res4 = client.post(f"/api/v1/intel/dossier/{person.id}/regenerate", headers={"Authorization": "Bearer t"})
        assert res4.status_code == 200
        data4 = res4.json()
        assert data4["from_cache"] is False
    finally:
        db.close()

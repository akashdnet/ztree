"""Unit tests for time-pattern analysis and synchronous activity detection (§12.4, T11.5)."""

from datetime import UTC, datetime
import uuid
import pytest
from fastapi.testclient import TestClient

from app.core.db import SessionLocal
from app.core.deps import get_current_user, limiter
from app.main import app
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
        db.query(NoteMention).delete()
        db.query(Note).delete()
        db.query(Relationship).delete()
        db.query(Person).delete()
        db.query(User).delete()
        db.commit()
    finally:
        db.close()
    yield
    app.dependency_overrides.pop(get_current_user, None)


def test_person_time_pattern_thresholds():
    """Verify peak month and peak weekday calculation (requires >= 8 notes)."""
    db = SessionLocal()
    try:
        p = Person(id=uuid.uuid4(), full_name="Pattern Subject", search_text="pattern")
        db.add(p)
        db.commit()

        # Add 7 notes (insufficient data, < 8)
        # All on Friday in March 2026: 2026-03-06 (Friday), 2026-03-13 (Friday), etc.
        for i in range(7):
            n = Note(
                id=uuid.uuid4(),
                person_id=p.id,
                category="general",
                priority="normal",
                body=f"Note {i}",
                created_at=datetime(2026, 3, 6 + i, 10, 0, 0, tzinfo=UTC),
                rank_ts=datetime(2026, 3, 6 + i, 10, 0, 0, tzinfo=UTC),
                search_text=f"note {i}",
            )
            db.add(n)
        db.commit()

        res = client.get(f"/api/v1/intel/time-patterns?person_id={p.id}", headers={"Authorization": "Bearer t"})
        assert res.status_code == 200, res.text
        data = res.json()

        assert len(data["person_patterns"]) == 1
        pat = data["person_patterns"][0]
        assert pat["total_notes"] == 7
        assert pat["has_sufficient_data"] is False
        assert pat["peak_month"] is None
        assert pat["peak_weekday"] is None

        # Add 3 more notes specifically on Fridays in March (e.g. 2026-03-20, 2026-03-27)
        # 2026-03-20 is Friday (weekday=4)
        # 2026-03-27 is Friday (weekday=4)
        # 2026-04-06 is Monday (month=4, weekday=0)
        n8 = Note(
            id=uuid.uuid4(),
            person_id=p.id,
            category="general",
            priority="normal",
            body="Note 8",
            created_at=datetime(2026, 3, 20, 10, 0, 0, tzinfo=UTC),  # Fri
            rank_ts=datetime(2026, 3, 20, 10, 0, 0, tzinfo=UTC),
            search_text="note 8",
        )
        n9 = Note(
            id=uuid.uuid4(),
            person_id=p.id,
            category="general",
            priority="normal",
            body="Note 9",
            created_at=datetime(2026, 3, 27, 10, 0, 0, tzinfo=UTC),  # Fri
            rank_ts=datetime(2026, 3, 27, 10, 0, 0, tzinfo=UTC),
            search_text="note 9",
        )
        n10 = Note(
            id=uuid.uuid4(),
            person_id=p.id,
            category="general",
            priority="normal",
            body="Note 10",
            created_at=datetime(2026, 4, 6, 10, 0, 0, tzinfo=UTC),  # Mon
            rank_ts=datetime(2026, 4, 6, 10, 0, 0, tzinfo=UTC),
            search_text="note 10",
        )
        db.add_all([n8, n9, n10])
        db.commit()

        res2 = client.get(f"/api/v1/intel/time-patterns?person_id={p.id}", headers={"Authorization": "Bearer t"})
        assert res2.status_code == 200
        data2 = res2.json()

        pat2 = data2["person_patterns"][0]
        assert pat2["total_notes"] == 10
        assert pat2["has_sufficient_data"] is True
        assert pat2["peak_month"] == 3
        assert pat2["peak_month_name"] == "March"
        assert pat2["peak_month_name_bn"] == "মার্চ"
        assert pat2["peak_weekday"] == 4  # Friday
        assert pat2["peak_weekday_name"] == "Friday"
        assert pat2["peak_weekday_name_bn"] == "শুক্রবার"
    finally:
        db.close()


def test_synchronous_activity_detection():
    """Verify synchronous activity detection between persons with shared calendar days."""
    db = SessionLocal()
    try:
        p_a = Person(id=uuid.uuid4(), full_name="Person Alpha", search_text="alpha")
        p_b = Person(id=uuid.uuid4(), full_name="Person Beta", search_text="beta")
        p_c = Person(id=uuid.uuid4(), full_name="Person Gamma", search_text="gamma")  # Mentioned
        p_d = Person(id=uuid.uuid4(), full_name="Person Delta", search_text="delta")  # Insufficient days
        db.add_all([p_a, p_b, p_c, p_d])
        db.commit()

        # Target dates:
        # Day 1: 2026-05-01
        # Day 2: 2026-05-02
        # Day 3: 2026-05-03
        # Day 4: 2026-05-04
        # Day 5: 2026-05-05 (only A)
        # Day 6: 2026-05-06 (only B)

        # Alpha active on Days 1, 2, 3, 4, 5 (5 days)
        for i, day in enumerate([1, 2, 3, 4, 5]):
            n = Note(
                id=uuid.uuid4(),
                person_id=p_a.id,
                category="general",
                priority="normal",
                body=f"Alpha Note {day}",
                created_at=datetime(2026, 5, day, 10, 0, 0, tzinfo=UTC),
                rank_ts=datetime(2026, 5, day, 10, 0, 0, tzinfo=UTC),
                search_text=f"alpha note {day}",
            )
            db.add(n)

        # Beta active on Days 1, 2, 3, 4, 6 (5 days)
        for i, day in enumerate([1, 2, 3, 4, 6]):
            n = Note(
                id=uuid.uuid4(),
                person_id=p_b.id,
                category="general",
                priority="normal",
                body=f"Beta Note {day}",
                created_at=datetime(2026, 5, day, 11, 0, 0, tzinfo=UTC),
                rank_ts=datetime(2026, 5, day, 11, 0, 0, tzinfo=UTC),
                search_text=f"beta note {day}",
            )
            db.add(n)

        # Delta active only on Days 1, 2 (2 days < 4 threshold)
        for i, day in enumerate([1, 2]):
            n = Note(
                id=uuid.uuid4(),
                person_id=p_d.id,
                category="general",
                priority="normal",
                body=f"Delta Note {day}",
                created_at=datetime(2026, 5, day, 12, 0, 0, tzinfo=UTC),
                rank_ts=datetime(2026, 5, day, 12, 0, 0, tzinfo=UTC),
                search_text=f"delta note {day}",
            )
            db.add(n)

        db.commit()

        # Now test Gamma (p_c): Gamma has NO direct notes, but is mentioned in notes on Days 1, 2, 3, 4
        # We add NoteMentions for Gamma on Alpha's notes for Days 1, 2, 3, 4
        alpha_notes = db.query(Note).filter(Note.person_id == p_a.id).order_by(Note.created_at).all()
        for an in alpha_notes[:4]:
            m = NoteMention(note_id=an.id, person_id=p_c.id)
            db.add(m)
        db.commit()

        from app.graph.store import get_graph_store
        get_graph_store()._last_check = 0.0

        res = client.get("/api/v1/intel/time-patterns", headers={"Authorization": "Bearer t"})
        assert res.status_code == 200, res.text
        data = res.json()

        sync_pairs = data["sync_activity_pairs"]
        # Alpha & Beta: shared = 4 (Days 1, 2, 3, 4), union = 6, jaccard = 4/6 = 0.6667 >= 0.5
        # Alpha & Gamma: Gamma has 4 days (Days 1, 2, 3, 4), Alpha has 5 days (Days 1..5)
        #   shared = 4, union = 5, jaccard = 4/5 = 0.8 >= 0.5
        # Delta: has 2 days < 4 -> never in pairs!

        p_ids = {sp["person_a"]["id"] for sp in sync_pairs} | {sp["person_b"]["id"] for sp in sync_pairs}
        assert str(p_d.id) not in p_ids, "Delta should not appear due to < 4 active days"
        assert str(p_a.id) in p_ids
        assert str(p_b.id) in p_ids
        assert str(p_c.id) in p_ids

        # Verify Alpha and Beta pair details
        ab_pair = next(
            sp for sp in sync_pairs
            if {sp["person_a"]["id"], sp["person_b"]["id"]} == {str(p_a.id), str(p_b.id)}
        )
        assert ab_pair["shared_days_count"] == 4
        assert ab_pair["days_a_count"] in (5, 5)
        assert ab_pair["jaccard"] == round(4 / 6, 4)
        assert ab_pair["score"] == round((4 / 6) * 4 / 10.0, 4)
        assert "2026-05-01" in ab_pair["shared_dates"]
        assert "2026-05-04" in ab_pair["shared_dates"]

        # Filter by person_id=p_b.id
        res_b = client.get(f"/api/v1/intel/time-patterns?person_id={p_b.id}", headers={"Authorization": "Bearer t"})
        assert res_b.status_code == 200
        data_b = res_b.json()
        for sp in data_b["sync_activity_pairs"]:
            assert str(p_b.id) in (sp["person_a"]["id"], sp["person_b"]["id"])
    finally:
        db.close()

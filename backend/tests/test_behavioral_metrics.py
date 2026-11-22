"""Unit tests for behavioral metrics using freezegun time-travel fixtures (§12.3, T11.4)."""

import uuid
from datetime import UTC, date, datetime, timedelta
from freezegun import freeze_time
import pytest
from fastapi.testclient import TestClient

from app.core.db import SessionLocal
from app.core.deps import get_current_user, limiter
from app.main import app
from app.models.group import FamilyGroup, GroupMember
from app.models.note import Note, NoteMention
from app.models.person import Person
from app.models.relationship import Relationship, RelationshipHistory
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
        db.query(GroupMember).delete()
        db.query(FamilyGroup).delete()
        db.query(RelationshipHistory).delete()
        db.query(Relationship).delete()
        db.query(Person).delete()
        db.query(User).delete()
        db.commit()
    finally:
        db.close()
    yield
    app.dependency_overrides.pop(get_current_user, None)


def create_auth_headers():
    return {"Authorization": "Bearer dummy_token"}


def test_reliability_metric_time_travel():
    """Verify Laplace-smoothed reliability metric using freeze_time."""
    headers = create_auth_headers()
    db = SessionLocal()
    try:
        with freeze_time("2026-01-01 10:00:00"):
            person = Person(id=uuid.uuid4(), full_name="Commitment Test Subject", search_text="subject")
            db.add(person)
            db.commit()

            # Note 1: due 2026-01-10
            n1 = Note(
                id=uuid.uuid4(),
                person_id=person.id,
                category="money",
                priority="important",
                body="Will repay debt by 10th",
                due_date=date(2026, 1, 10),
                is_resolved=False,
                rank_ts=datetime.now(UTC),
                search_text="debt",
            )
            # Note 2: due 2026-01-15
            n2 = Note(
                id=uuid.uuid4(),
                person_id=person.id,
                category="followup",
                priority="normal",
                body="Deliver documents by 15th",
                due_date=date(2026, 1, 15),
                is_resolved=False,
                rank_ts=datetime.now(UTC),
                search_text="deliver",
            )
            db.add_all([n1, n2])
            db.commit()

        # Time travel: 2026-01-08 (Resolve note 1 before due date -> kept)
        with freeze_time("2026-01-08 12:00:00"):
            n1_db = db.query(Note).filter(Note.id == n1.id).first()
            n1_db.is_resolved = True
            n1_db.resolved_at = datetime(2026, 1, 8, 12, 0, 0, tzinfo=UTC)
            db.commit()

        # Time travel: 2026-01-20 (Note 2 is now overdue and unresolved -> broken)
        with freeze_time("2026-01-20 12:00:00"):
            res = client.get(f"/api/v1/intel/person/{person.id}/metrics", headers=headers)
            assert res.status_code == 200, res.text
            data = res.json()

            rel = data["reliability"]
            # kept = 1, broken = 1 -> Laplace: 100 * (1 + 1) / (1 + 1 + 2) = 50.0%
            assert rel["value"] == 50.0
            assert rel["n"] == 2
            assert rel["confidence"] == "low"  # n < 3

        # Add two more kept commitments:
        with freeze_time("2026-01-22 10:00:00"):
            n3 = Note(
                id=uuid.uuid4(),
                person_id=person.id,
                category="followup",
                priority="normal",
                body="Followup 3",
                due_date=date(2026, 1, 25),
                is_resolved=True,
                resolved_at=datetime(2026, 1, 23, 10, 0, 0, tzinfo=UTC),
                rank_ts=datetime.now(UTC),
                search_text="f3",
            )
            n4 = Note(
                id=uuid.uuid4(),
                person_id=person.id,
                category="money",
                priority="urgent",
                body="Money 4",
                due_date=date(2026, 1, 26),
                is_resolved=True,
                resolved_at=datetime(2026, 1, 24, 10, 0, 0, tzinfo=UTC),
                rank_ts=datetime.now(UTC),
                search_text="m4",
            )
            db.add_all([n3, n4])
            db.commit()

        # Query at 2026-01-28: kept = 3, broken = 1 -> n = 4 -> Laplace: 100 * (3 + 1) / (3 + 1 + 2) = 66.67%
        with freeze_time("2026-01-28 12:00:00"):
            res2 = client.get(f"/api/v1/intel/person/{person.id}/metrics", headers=headers)
            assert res2.status_code == 200
            data2 = res2.json()

            rel2 = data2["reliability"]
            assert rel2["value"] == 66.67
            assert rel2["n"] == 4
            assert rel2["confidence"] == "medium"  # n >= 3
    finally:
        db.close()


def test_loyalty_volatility_metric_time_travel():
    """Verify loyalty volatility with 365-day cutoff and weighted events."""
    headers = create_auth_headers()
    db = SessionLocal()
    try:
        now_base = datetime(2026, 6, 1, 12, 0, 0, tzinfo=UTC)
        with freeze_time(now_base):
            p1 = Person(id=uuid.uuid4(), full_name="Volatile Person", search_text="volatile")
            p2 = Person(id=uuid.uuid4(), full_name="Partner Person", search_text="partner")
            db.add_all([p1, p2])
            db.commit()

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
            db.commit()

            # Event 1: 400 days ago (beyond 365 days -> ignored)
            h_old = RelationshipHistory(
                relationship_id=rel.id,
                at=now_base - timedelta(days=400),
                field="status",
                old_value="active",
                new_value="strained",
            )
            # Event 2: 60 days ago: status -> ended (+1.5)
            h_ended = RelationshipHistory(
                relationship_id=rel.id,
                at=now_base - timedelta(days=60),
                field="status",
                old_value="active",
                new_value="ended",
            )
            # Event 3: 30 days ago: strength changed by 2 (4 -> 2) (+1.0)
            h_str = RelationshipHistory(
                relationship_id=rel.id,
                at=now_base - timedelta(days=30),
                field="strength",
                old_value="4",
                new_value="2",
            )
            db.add_all([h_old, h_ended, h_str])
            db.commit()

            res = client.get(f"/api/v1/intel/person/{p1.id}/metrics", headers=headers)
            assert res.status_code == 200, res.text
            data = res.json()

            vol = data["loyalty_volatility"]
            # w = 1.5 + 1.0 = 2.5
            # volatility = 100 * (1 - exp(-2.5 / 6.0)) = 34.08%
            assert vol["value"] == 34.08
            assert vol["n"] == 2
    finally:
        db.close()


def test_defection_signal_flagging():
    """Verify defection signal trigger (score >= 5.0)."""
    headers = create_auth_headers()
    db = SessionLocal()
    try:
        now_base = datetime(2026, 5, 1, 12, 0, 0, tzinfo=UTC)
        with freeze_time(now_base):
            p_defect = Person(id=uuid.uuid4(), full_name="Defector Person", search_text="defector")
            p_colleague = Person(id=uuid.uuid4(), full_name="Faction Colleague", search_text="colleague")
            p_rival = Person(id=uuid.uuid4(), full_name="Opponent Rival", search_text="rival")
            db.add_all([p_defect, p_colleague, p_rival])
            db.commit()

            # Group containing p_defect and p_colleague
            gid = uuid.uuid4()
            grp = FamilyGroup(id=gid, root_group_id=gid, name="Faction Group", kind="political_circle")
            db.add(grp)
            db.commit()

            gm1 = GroupMember(id=uuid.uuid4(), group_id=grp.id, root_group_id=grp.id, person_id=p_defect.id)
            gm2 = GroupMember(id=uuid.uuid4(), group_id=grp.id, root_group_id=grp.id, person_id=p_colleague.id)
            db.add_all([gm1, gm2])
            db.commit()

            # Rival is in conflict with colleague
            u_rc, v_rc = (p_rival.id, p_colleague.id) if p_rival.id < p_colleague.id else (p_colleague.id, p_rival.id)
            r_conflict = Relationship(
                id=uuid.uuid4(),
                person_a_id=u_rc,
                person_b_id=v_rc,
                category="conflict",
                type_code="rival",
                strength=4,
                status="active",
            )

            # Defector's relationship to colleague dropped strength in last 90d (+2 points)
            u_dc, v_dc = (p_defect.id, p_colleague.id) if p_defect.id < p_colleague.id else (p_colleague.id, p_defect.id)
            r_dc = Relationship(
                id=uuid.uuid4(),
                person_a_id=u_dc,
                person_b_id=v_dc,
                category="power",
                type_code="colleague",
                strength=2,
                status="active",
            )

            # Defector newly allied with Rival in last 90d (+3 points)
            u_dr, v_dr = (p_defect.id, p_rival.id) if p_defect.id < p_rival.id else (p_rival.id, p_defect.id)
            r_dr = Relationship(
                id=uuid.uuid4(),
                person_a_id=u_dr,
                person_b_id=v_dr,
                category="power",
                type_code="colleague",
                strength=4,
                status="active",
            )
            db.add_all([r_conflict, r_dc, r_dr])
            db.commit()

            # Add relationship history within 90 days
            h_drop = RelationshipHistory(
                relationship_id=r_dc.id,
                at=now_base - timedelta(days=20),
                field="strength",
                old_value="5",
                new_value="2",
            )
            h_ally = RelationshipHistory(
                relationship_id=r_dr.id,
                at=now_base - timedelta(days=10),
                field="created",
                old_value=None,
                new_value="created",
            )
            db.add_all([h_drop, h_ally])
            db.commit()

            from app.graph.store import get_graph_store
            get_graph_store()._last_check = 0.0

            res = client.get(f"/api/v1/intel/person/{p_defect.id}/metrics", headers=headers)
            assert res.status_code == 200, res.text
            data = res.json()

            defect = data["defection_signal"]
            # 2 (strength drop) + 3 (new alliance with rival) = 5.0 -> FLAGGED!
            assert defect["value"] == 5.0
            assert defect["label"] == "FLAGGED"
    finally:
        db.close()

"""Tests for signed-graph alerts (§12.2.1, §12.2.2)."""

import uuid
from datetime import UTC, datetime
import pytest
from fastapi.testclient import TestClient

from app.core.db import SessionLocal
from app.core.deps import limiter
from app.core.security import create_access_token
from app.main import app
from app.models.person import Person
from app.models.relationship import Relationship
from app.models.user import User

client = TestClient(app)


@pytest.fixture(autouse=True)
def clean_db():
    limiter.enabled = False
    from app.graph.store import get_graph_store

    store = get_graph_store()
    store._version = -1
    store._last_check = 0.0

    db = SessionLocal()
    try:
        db.query(Relationship).delete()
        db.query(Person).delete()
        db.query(User).delete()
        db.commit()
    finally:
        db.close()


def create_auth_headers():
    db = SessionLocal()
    try:
        user = User(
            username=f"owner_{uuid.uuid4().hex[:6]}",
            password_hash="test_hash",
        )
        db.add(user)
        db.commit()
        token = create_access_token(user.id, user.username)
        return {"Authorization": f"Bearer {token}"}
    finally:
        db.close()


def test_double_agent_detection():
    """Verify double agent detection with medium and high severity."""
    headers = create_auth_headers()
    db = SessionLocal()
    try:
        # Create Owner, Person X, Person A, Person B
        owner = Person(
            id=uuid.uuid4(),
            full_name="Ego Owner",
            is_self=True,
            search_text="ego owner",
        )
        px = Person(
            id=uuid.uuid4(),
            full_name="Double Agent X",
            is_self=False,
            search_text="double agent x",
        )
        pa = Person(
            id=uuid.uuid4(),
            full_name="Faction Leader A",
            is_self=False,
            search_text="faction leader a",
        )
        pb = Person(
            id=uuid.uuid4(),
            full_name="Faction Leader B",
            is_self=False,
            search_text="faction leader b",
        )
        db.add_all([owner, px, pa, pb])
        db.commit()

        # 1. Non-owner triangle: X positive to A (strength 4), X positive to B (strength 3), A-B conflict (strength 3)
        # Canonical order pairs
        p_xa1, p_xa2 = (px.id, pa.id) if px.id < pa.id else (pa.id, px.id)
        r_xa = Relationship(
            id=uuid.uuid4(),
            person_a_id=p_xa1,
            person_b_id=p_xa2,
            category="social",
            type_code="friend",
            strength=4,
            status="active",
        )

        p_xb1, p_xb2 = (px.id, pb.id) if px.id < pb.id else (pb.id, px.id)
        r_xb = Relationship(
            id=uuid.uuid4(),
            person_a_id=p_xb1,
            person_b_id=p_xb2,
            category="social",
            type_code="friend",
            strength=3,
            status="active",
        )

        p_ab1, p_ab2 = (pa.id, pb.id) if pa.id < pb.id else (pb.id, pa.id)
        r_ab = Relationship(
            id=uuid.uuid4(),
            person_a_id=p_ab1,
            person_b_id=p_ab2,
            category="conflict",
            type_code="rival",
            strength=3,
            status="active",
        )

        db.add_all([r_xa, r_xb, r_ab])
        db.commit()

        # Test alerts endpoint
        res = client.get("/api/v1/intel/alerts", headers=headers)
        assert res.status_code == 200, res.text
        data = res.json()

        assert len(data["double_agents"]) == 1
        da = data["double_agents"][0]
        assert da["person_x"]["id"] == str(px.id)
        assert da["severity"] == "medium"
        assert da["is_owner_involved"] is False
        assert da["strength_a"] in (3, 4)
        assert da["strength_b"] in (3, 4)
        assert da["conflict_strength"] == 3

        # Now link Owner strongly to A (strength 5) -> A is in owner's inner circle (closeness = 1.0 >= 0.3)
        p_oa1, p_oa2 = (owner.id, pa.id) if owner.id < pa.id else (pa.id, owner.id)
        r_oa = Relationship(
            id=uuid.uuid4(),
            person_a_id=p_oa1,
            person_b_id=p_oa2,
            category="family",
            type_code="sibling",
            strength=5,
            status="active",
        )
        db.add(r_oa)
        db.commit()

        # Invalidate TTL cache to force graph store refresh
        from app.graph.store import get_graph_store

        get_graph_store()._last_check = 0.0

        # Re-fetch alerts
        res2 = client.get("/api/v1/intel/alerts", headers=headers)
        assert res2.status_code == 200
        data2 = res2.json()

        assert len(data2["double_agents"]) == 1
        da2 = data2["double_agents"][0]
        # Should now be escalated to high severity because A is in owner's inner circle!
        assert da2["severity"] == "high"
        assert da2["is_owner_involved"] is True
    finally:
        db.close()


def test_opponent_circle_risk_detection():
    """Verify opponent-circle risk detection where opponent links to owner's circle."""
    headers = create_auth_headers()
    db = SessionLocal()
    try:
        # Owner, Opponent O, Infiltrated Person P
        owner = Person(
            id=uuid.uuid4(),
            full_name="Ego Owner",
            is_self=True,
            search_text="ego owner",
        )
        opp = Person(
            id=uuid.uuid4(),
            full_name="Rival Opponent",
            is_self=False,
            search_text="rival opponent",
        )
        p_circle = Person(
            id=uuid.uuid4(),
            full_name="Circle Ally",
            is_self=False,
            search_text="circle ally",
        )
        db.add_all([owner, opp, p_circle])
        db.commit()

        # 1. Owner has conflict with Opponent (strength 3)
        p_oo1, p_oo2 = (owner.id, opp.id) if owner.id < opp.id else (opp.id, owner.id)
        r_conflict = Relationship(
            id=uuid.uuid4(),
            person_a_id=p_oo1,
            person_b_id=p_oo2,
            category="conflict",
            type_code="rival",
            strength=3,
            status="active",
        )

        # 2. Owner has strong connection to P_circle (strength 5 -> closeness = 1.0 >= 0.2)
        p_op1, p_op2 = (owner.id, p_circle.id) if owner.id < p_circle.id else (p_circle.id, owner.id)
        r_owner_p = Relationship(
            id=uuid.uuid4(),
            person_a_id=p_op1,
            person_b_id=p_op2,
            category="social",
            type_code="friend",
            strength=5,
            status="active",
        )

        # 3. Opponent has positive relationship to P_circle (strength 4)
        p_opp_p1, p_opp_p2 = (opp.id, p_circle.id) if opp.id < p_circle.id else (p_circle.id, opp.id)
        r_opp_p = Relationship(
            id=uuid.uuid4(),
            person_a_id=p_opp_p1,
            person_b_id=p_opp_p2,
            category="business",
            type_code="partner",
            strength=4,
            status="active",
        )

        db.add_all([r_conflict, r_owner_p, r_opp_p])
        db.commit()

        # Fetch alerts
        res = client.get("/api/v1/intel/alerts", headers=headers)
        assert res.status_code == 200, res.text
        data = res.json()

        assert len(data["opponent_risks"]) == 1
        risk_alert = data["opponent_risks"][0]
        assert risk_alert["opponent"]["id"] == str(opp.id)
        assert risk_alert["conflict_strength"] == 3
        # closeness = 1.0, w(P, O) = 4/5 = 0.8 -> total_risk = 0.8
        assert risk_alert["total_risk"] == 0.8
        assert len(risk_alert["infiltrated_neighbors"]) == 1
        inf = risk_alert["infiltrated_neighbors"][0]
        assert inf["person"]["id"] == str(p_circle.id)
        assert inf["closeness"] == 1.0
        assert inf["strength"] == 4
        assert inf["contribution"] == 0.8
    finally:
        db.close()

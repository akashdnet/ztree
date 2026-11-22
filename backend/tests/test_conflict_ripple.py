"""Unit tests for Conflict Ripple simulation (§13.1, T12.2).

Hand-built graph with mathematically exact expected crossfire, exposure,
retaliation risk, and silver lining values.
"""

from datetime import UTC, datetime
import math
import uuid
import pytest
from fastapi.testclient import TestClient

from app.core.db import SessionLocal
from app.core.deps import get_current_user, limiter
from app.graph.store import get_graph_store
from app.main import app
from app.models.institution import Institution, PersonInstitution
from app.models.note import Note
from app.models.person import Person
from app.models.relationship import Relationship
from app.models.user import User

client = TestClient(app)


@pytest.fixture(autouse=True)
def clean_db():
    limiter.enabled = False
    test_user = User(id=uuid.uuid4(), username="test_owner", password_hash="test")
    app.dependency_overrides[get_current_user] = lambda: test_user
    store = get_graph_store()
    store._version = -1
    store._last_check = 0.0

    db = SessionLocal()
    try:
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


def test_conflict_ripple_hand_built_graph():
    """Verify Conflict Ripple calculations on a hand-built graph where expected values are computed by hand."""
    db = SessionLocal()
    try:
        # 1. Create nodes:
        ego = Person(id=uuid.uuid4(), full_name="Owner Ego", is_self=True, search_text="owner")
        target = Person(id=uuid.uuid4(), full_name="Target Person", search_text="target")
        p1 = Person(id=uuid.uuid4(), full_name="Person One", search_text="p1")
        p2 = Person(id=uuid.uuid4(), full_name="Person Two", search_text="p2")
        p3 = Person(id=uuid.uuid4(), full_name="Person Three", search_text="p3")
        x_hub = Person(id=uuid.uuid4(), full_name="Intermediate Hub", search_text="xhub")
        opp = Person(id=uuid.uuid4(), full_name="Opponent Enemy", search_text="opponent")
        db.add_all([ego, target, p1, p2, p3, x_hub, opp])
        db.commit()

        def make_rel(pa, pb, cat, code, strength, status="active"):
            u, v = (pa.id, pb.id) if pa.id < pb.id else (pb.id, pa.id)
            return Relationship(
                id=uuid.uuid4(),
                person_a_id=u,
                person_b_id=v,
                category=cat,
                type_code=code,
                strength=strength,
                status=status,
            )

        # Edges:
        # Ego <-> P1: family, str=5 (weight 1.0) -> closeness(P1) = 1.0
        r_ego_p1 = make_rel(ego, p1, "family", "sibling", 5)
        # Target <-> P1: social, str=4 (weight 0.8) -> Tie(T, P1) = 0.8
        # Expected crossfire(P1) = 1.0 * 0.8 = 0.80
        r_t_p1 = make_rel(target, p1, "social", "friend", 4)

        # Ego <-> P2: social, str=3 (weight 0.6) -> closeness(P2) = 0.6
        r_ego_p2 = make_rel(ego, p2, "social", "friend", 3)
        # Target <-> X_hub: power, str=2 (weight 0.4)
        r_t_x = make_rel(target, x_hub, "power", "colleague", 2)
        # X_hub <-> P2: power, str=5 (weight 1.0)
        # 2-hop Tie(T, P2) = 0.4 * 1.0 * 0.5 = 0.20
        # Expected crossfire(P2) = 0.6 * 0.20 = 0.12
        r_x_p2 = make_rel(x_hub, p2, "power", "colleague", 5)

        # Ego <-> P3: power, str=1 (weight 0.2) -> closeness(P3) = 0.2
        r_ego_p3 = make_rel(ego, p3, "power", "client", 1)
        # Target <-> P3: power, str=1 (weight 0.2) -> Tie(T, P3) = 0.2
        # Expected crossfire(P3) = 0.2 * 0.2 = 0.04 (filtered out because <= 0.05)
        r_t_p3 = make_rel(target, p3, "power", "client", 1)

        # Target holds power over P1 (owner circle):
        # Target is boss over P1 (taking into account directed canonical ordering in DB)
        if target.id < p1.id:
            r_t_boss_p1 = Relationship(
                id=uuid.uuid4(),
                person_a_id=target.id,
                person_b_id=p1.id,
                category="power",
                type_code="boss",
                strength=4,
                status="active",
            )
        else:
            r_t_boss_p1 = Relationship(
                id=uuid.uuid4(),
                person_a_id=p1.id,
                person_b_id=target.id,
                category="power",
                type_code="subordinate",
                strength=4,
                status="active",
            )

        # Enemy of enemy (Silver lining):
        # Target <-> Opponent: conflict, str=4
        r_t_opp = make_rel(target, opp, "conflict", "rival", 4)
        # Ego <-> Opponent: social, str=3 (weight 0.6) -> closeness = 0.6 > 0
        r_ego_opp = make_rel(ego, opp, "social", "friend", 3)

        db.add_all([r_ego_p1, r_t_p1, r_ego_p2, r_t_x, r_x_p2, r_ego_p3, r_t_p3, r_t_boss_p1, r_t_opp, r_ego_opp])
        db.commit()

        # Institutions:
        inst = Institution(id=uuid.uuid4(), name="Chamber of Commerce", type="business")
        db.add(inst)
        db.commit()

        # Target is currently linked to inst
        pi_t = PersonInstitution(
            id=uuid.uuid4(),
            person_id=target.id,
            institution_id=inst.id,
            designation="Executive Member",
            is_current=True,
        )
        # P1 (in owner circle, closeness=1.0 >= 0.2) is also currently linked to inst
        pi_p1 = PersonInstitution(
            id=uuid.uuid4(),
            person_id=p1.id,
            institution_id=inst.id,
            designation="Director",
            is_current=True,
        )
        db.add_all([pi_t, pi_p1])

        # Notes: Unresolved payable note to Target = 50,000 BDT
        n_pay = Note(
            id=uuid.uuid4(),
            person_id=target.id,
            category="money",
            priority="important",
            body="Pending payment for supply contract",
            amount=50000.0,
            money_direction="payable",
            is_resolved=False,
            rank_ts=datetime.now(UTC),
            search_text="supply contract payment",
        )
        db.add(n_pay)
        db.commit()

        get_graph_store()._last_check = 0.0

        # Run simulation
        res = client.post(
            "/api/v1/decision/conflict",
            headers={"Authorization": "Bearer t"},
            json={"target_id": str(target.id)},
        )
        assert res.status_code == 200, res.text
        data = res.json()

        assert data["is_estimate"] is True
        assert data["target"]["id"] == str(target.id)

        # 1. Verify Crossfire List
        # Expected: P1 (0.80, family), P2 (0.30, friend). P3 (0.04) must NOT be present!
        cf_list = data["crossfire_list"]
        cf_ids = [cf["person"]["id"] for cf in cf_list]
        assert str(p1.id) in cf_ids
        assert str(p2.id) in cf_ids
        assert str(p3.id) not in cf_ids, "P3 has crossfire 0.04 <= 0.05 and must be excluded"

        p1_cf = next(cf for cf in cf_list if cf["person"]["id"] == str(p1.id))
        assert p1_cf["closeness"] == 1.0
        assert p1_cf["tie_to_target"] == 0.8
        assert p1_cf["crossfire_score"] == 0.80
        assert p1_cf["relationship_category"] == "family"

        p2_cf = next(cf for cf in cf_list if cf["person"]["id"] == str(p2.id))
        assert p2_cf["closeness"] == 0.6
        assert p2_cf["tie_to_target"] == 0.2
        assert p2_cf["crossfire_score"] == 0.12
        assert p2_cf["relationship_category"] == "friend"

        # 2. Verify Institutional Exposure
        # Inst has P1 (closeness = 1.0), owner not linked.
        # expected exposure = 100 * (1 - exp(-1.0 / 2)) = 100 * (1 - e^-0.5) = 39.35
        expected_exp = round(100.0 * (1.0 - math.exp(-1.0 / 2.0)), 2)
        assert data["exposure_score"] == expected_exp
        assert len(data["institutional_exposure"]) == 1
        inst_exp = data["institutional_exposure"][0]
        assert inst_exp["institution_name"] == "Chamber of Commerce"
        assert inst_exp["is_owner_linked"] is False
        assert inst_exp["closeness_sum"] == 1.0

        # 3. Verify Retaliation Risk
        ret = data["retaliation_risk"]
        assert ret["payable_amount"] == 50000.0
        assert ret["holds_power_over_circle"] is True
        # leverage = min(1, 50000/100000 + 0.3) = 0.5 + 0.3 = 0.80
        assert ret["leverage_score"] == 0.80
        assert ret["score"] > 0
        assert ret["label"] in ("low", "medium", "high")

        # 4. Verify Silver Lining
        # Opponent has conflict str=4 with target, closeness=0.6 to ego
        assert len(data["silver_lining"]) == 1
        sl = data["silver_lining"][0]
        assert sl["person"]["id"] == str(opp.id)
        assert sl["conflict_strength_with_target"] == 4
        assert sl["closeness_to_owner"] == 0.6

        # 5. Highlight node IDs
        highlights = data["highlight_node_ids"]
        assert str(target.id) in highlights
        assert str(p1.id) in highlights
        assert str(p2.id) in highlights
        assert str(opp.id) in highlights
    finally:
        db.close()

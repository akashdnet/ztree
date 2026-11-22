"""Unit tests for Alliance & Deal Ripple simulation (§13.2, T12.3).

Hand-built graph with mathematically exact expected gains, hidden losses, and net calculations.
"""

from datetime import UTC, datetime
import math
import uuid
import pytest
from fastapi.testclient import TestClient

from app.core.constants import ALLIANCE_GAIN_REF_P95, ALLIANCE_LOSS_REF_P95
from app.core.db import SessionLocal
from app.core.deps import get_current_user, limiter
from app.graph.store import get_graph_store
from app.main import app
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
        db.query(Relationship).delete()
        db.query(Person).delete()
        db.query(User).delete()
        db.commit()
    finally:
        db.close()
    yield
    app.dependency_overrides.pop(get_current_user, None)


def test_alliance_ripple_hand_built_graph():
    """Verify Alliance & Deal Ripple calculations on a hand-built graph with exact expected values."""
    db = SessionLocal()
    try:
        # 1. Create Nodes
        ego = Person(id=uuid.uuid4(), full_name="Owner Ego", is_self=True, search_text="owner")
        target = Person(id=uuid.uuid4(), full_name="Target Deal Partner", search_text="target")
        p_owner_1 = Person(id=uuid.uuid4(), full_name="Owner Circle One", search_text="po1")
        p_owner_2 = Person(id=uuid.uuid4(), full_name="Owner Circle Two", search_text="po2")
        t_inner = Person(id=uuid.uuid4(), full_name="Target Inner Ally", search_text="tinner")
        p_gain_biz = Person(id=uuid.uuid4(), full_name="Gain Person Biz", search_text="pgain1")
        p_gain_soc = Person(id=uuid.uuid4(), full_name="Gain Person Soc", search_text="pgain2")
        p_near = Person(id=uuid.uuid4(), full_name="Already Close Person", search_text="pnear")

        db.add_all([ego, target, p_owner_1, p_owner_2, t_inner, p_gain_biz, p_gain_soc, p_near])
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

        # 2. Edges:
        # Owner -> p_owner_1 (closeness = 1.0 >= 0.20)
        r_ego_po1 = make_rel(ego, p_owner_1, "family", "sibling", 5)
        # Owner -> p_owner_2 (closeness = 0.6 >= 0.20)
        r_ego_po2 = make_rel(ego, p_owner_2, "social", "friend", 3)

        # p_near: connected to Ego with str=1 (closeness = 0.2 >= 0.10, inside owner's reach)
        # and connected to Target with str=1 (weight 0.2).
        # Path Ego -> p_near -> Target has weight 0.2 * 0.2 = 0.04.
        # Thus, target's contacts have closeness <= 0.04 * 1.0 = 0.04 < 0.10 (outside owner's reach),
        # while p_near has closeness = 0.20 >= 0.10 (inside owner's reach).
        r_ego_pnear = make_rel(ego, p_near, "social", "friend", 1)
        r_t_near = make_rel(target, p_near, "social", "friend", 1)

        # Target -> t_inner (strength=5, weight=1.0 -> Tie=1.0 >= 0.5 inner circle)
        r_t_inner = make_rel(target, t_inner, "social", "friend", 5)

        # Target -> p_gain_biz (business edge, strength=4, weight=0.8, closeness <= 0.04 < 0.10)
        # Should get 1.2x business/power multiplier
        r_t_gain_biz = make_rel(target, p_gain_biz, "business", "client", 4)

        # Target -> p_gain_soc (social edge, strength=3, weight=0.6, closeness <= 0.04 < 0.10)
        # Should get 1.0x multiplier
        r_t_gain_soc = make_rel(target, p_gain_soc, "social", "friend", 3)

        # Hidden losses:
        # (a) p_owner_1 (closeness=1.0) has direct conflict with target (str=4)
        # expected loss = 1.0 * (4 / 5.0) = 0.80
        r_po1_target_conflict = make_rel(p_owner_1, target, "conflict", "rival", 4)

        # (b) p_owner_2 (closeness=0.6) has conflict with t_inner (str=3)
        # expected loss = 0.5 * 0.6 * (3 / 5.0) = 0.18
        r_po2_tinner_conflict = make_rel(p_owner_2, t_inner, "conflict", "rival", 3)

        db.add_all([
            r_ego_po1,
            r_ego_po2,
            r_ego_pnear,
            r_t_inner,
            r_t_gain_biz,
            r_t_gain_soc,
            r_t_near,
            r_po1_target_conflict,
            r_po2_tinner_conflict,
        ])
        db.commit()

        get_graph_store()._last_check = 0.0

        # Run simulation
        res = client.post(
            "/api/v1/decision/alliance",
            headers={"Authorization": "Bearer t"},
            json={"target_id": str(target.id)},
        )
        assert res.status_code == 200, res.text
        data = res.json()

        assert data["is_estimate"] is True
        assert data["net_label"] == "indicative only"
        assert data["target"]["id"] == str(target.id)

        # 1. Verify Gains
        gains = data["gains"]
        gain_ids = [g["person"]["id"] for g in gains]
        assert str(p_gain_biz.id) in gain_ids
        assert str(p_gain_soc.id) in gain_ids
        assert str(t_inner.id) in gain_ids
        assert str(p_near.id) not in gain_ids, "p_near has closeness >= 0.10 and must be excluded"

        biz_item = next(g for g in gains if g["person"]["id"] == str(p_gain_biz.id))
        assert biz_item["has_business_power_edge"] is True
        assert biz_item["tie_to_target"] == 0.8
        assert biz_item["closeness_to_owner"] == 0.032
        # gain = 0.8 * (0.5 + 0.5 * inf_norm) * 1.2
        expected_biz_gain = round(0.8 * (0.5 + 0.5 * biz_item["influence_score"]) * 1.2, 4)
        assert biz_item["gain_score"] == expected_biz_gain

        soc_item = next(g for g in gains if g["person"]["id"] == str(p_gain_soc.id))
        assert soc_item["has_business_power_edge"] is False
        assert soc_item["tie_to_target"] == 0.6
        expected_soc_gain = round(0.6 * (0.5 + 0.5 * soc_item["influence_score"]) * 1.0, 4)
        assert soc_item["gain_score"] == expected_soc_gain

        assert data["gain_sum"] > 0

        # 2. Verify Losses
        losses = data["losses"]
        assert len(losses) == 2

        # Loss (a): p_owner_1 direct conflict with target
        loss_a = next(l for l in losses if l["person"]["id"] == str(p_owner_1.id))
        assert loss_a["is_direct_target_conflict"] is True
        assert loss_a["target_conflict_person"]["id"] == str(target.id)
        assert loss_a["closeness_to_owner"] == 1.0
        assert loss_a["conflict_strength"] == 4
        assert loss_a["loss_score"] == 0.80

        # Loss (b): p_owner_2 conflict with t_inner (target's inner circle)
        loss_b = next(l for l in losses if l["person"]["id"] == str(p_owner_2.id))
        assert loss_b["is_direct_target_conflict"] is False
        assert loss_b["target_conflict_person"]["id"] == str(t_inner.id)
        assert loss_b["closeness_to_owner"] == 0.6
        assert loss_b["conflict_strength"] == 3
        assert loss_b["loss_score"] == 0.18

        expected_loss_sum = round(0.80 + 0.18, 4)
        assert data["loss_sum"] == expected_loss_sum

        # 3. Verify Net
        expected_net_norm = round((data["gain_sum"] / ALLIANCE_GAIN_REF_P95) - (expected_loss_sum / ALLIANCE_LOSS_REF_P95), 4)
        assert data["net_normalized"] == expected_net_norm
        assert data["net"] == round(data["gain_sum"] - expected_loss_sum, 4)

        # 4. Verify Highlight node IDs
        highlights = data["highlight_node_ids"]
        assert str(target.id) in highlights
        assert str(p_gain_biz.id) in highlights
        assert str(p_owner_1.id) in highlights
        assert str(p_owner_2.id) in highlights
        assert str(t_inner.id) in highlights

    finally:
        db.close()

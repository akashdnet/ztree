"""Unit tests for Mediator & Leverage Finder (§13.4, T12.5).

Verifies:
1. 'request' mode (get work done from T) scoring and candidate ranking.
2. Exclusion of candidates with conflict edges to owner or T.
3. 'mediate' mode (resolve conflict between T and other) scoring via min(Tie_T, Tie_O).
4. Exclusion of candidates with conflict edges to T or other.
5. Error handling when other_id is missing or identical in mediate mode.
"""

from datetime import UTC, datetime
import uuid
import pytest
from fastapi.testclient import TestClient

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


def test_mediator_finder_request_mode_and_conflict_exclusion():
    """Test 'request' mode and ensure conflicted persons are strictly excluded."""
    db = SessionLocal()
    try:
        ego = Person(id=uuid.uuid4(), full_name="Owner Ego", is_self=True, search_text="owner")
        target = Person(id=uuid.uuid4(), full_name="Target Person", search_text="target")
        m_good = Person(id=uuid.uuid4(), full_name="Good Intermediary", search_text="good")
        m_bad_owner = Person(id=uuid.uuid4(), full_name="Owner Opponent", search_text="badowner")
        m_bad_target = Person(id=uuid.uuid4(), full_name="Target Opponent", search_text="badtarget")

        db.add_all([ego, target, m_good, m_bad_owner, m_bad_target])
        db.commit()

        def make_rel(pa, pb, cat, code, strength=3, status="active"):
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

        # M_good:
        # Ego <-> M_good (social, friend, str=5 -> closeness=1.0)
        r_ego_good = make_rel(ego, m_good, "social", "friend", 5)
        # Target <-> M_good (business, colleague, str=4 -> Tie=0.8)
        r_target_good = make_rel(target, m_good, "business", "colleague", 4)

        # M_bad_owner:
        # Connected to Target positively
        r_target_bo = make_rel(target, m_bad_owner, "social", "friend", 5)
        # BUT has conflict edge to Ego!
        r_ego_bo_conflict = make_rel(ego, m_bad_owner, "conflict", "rival", 4)

        # M_bad_target:
        # Connected to Ego positively
        r_ego_bt = make_rel(ego, m_bad_target, "social", "friend", 5)
        # Connected to M_good (giving a 2-hop positive path from target: target -> good -> bad_target)
        r_good_bt = make_rel(m_good, m_bad_target, "social", "friend", 4)
        # BUT has conflict edge to Target!
        r_target_bt_conflict = make_rel(target, m_bad_target, "conflict", "rival", 4)

        db.add_all([
            r_ego_good,
            r_target_good,
            r_target_bo,
            r_ego_bo_conflict,
            r_ego_bt,
            r_good_bt,
            r_target_bt_conflict,
        ])
        db.commit()

        get_graph_store()._last_check = 0.0

        res = client.post(
            "/api/v1/decision/mediators",
            headers={"Authorization": "Bearer t"},
            json={"mode": "request", "target_id": str(target.id)},
        )
        assert res.status_code == 200, res.text
        data = res.json()

        assert data["mode"] == "request"
        assert data["is_estimate"] is True
        assert data["target"]["id"] == str(target.id)

        # M_good must be the top candidate
        candidates = data["candidates"]
        candidate_ids = [c["person"]["id"] for c in candidates]
        assert str(m_good.id) in candidate_ids
        assert str(m_bad_owner.id) not in candidate_ids, "Candidate with conflict to owner must be excluded"
        assert str(m_bad_target.id) not in candidate_ids, "Candidate with conflict to target must be excluded"
        assert data["excluded_count"] >= 2

        cand = next(c for c in candidates if c["person"]["id"] == str(m_good.id))
        assert cand["rank"] == 1
        assert cand["closeness_to_owner"] == 1.0
        assert cand["tie_to_target"] == 0.8
        assert cand["score"] > 0
        assert "১ম অগ্রাধিকার" in cand["recommended_approach"]

    finally:
        db.close()


def test_mediator_finder_mediate_mode_and_validations():
    """Test 'mediate' mode and validation of required other_id."""
    db = SessionLocal()
    try:
        ego = Person(id=uuid.uuid4(), full_name="Owner Ego", is_self=True, search_text="owner")
        target = Person(id=uuid.uuid4(), full_name="Party A (Target)", search_text="partyA")
        other = Person(id=uuid.uuid4(), full_name="Party B (Other)", search_text="partyB")
        m_neutral = Person(id=uuid.uuid4(), full_name="Neutral Respected Elder", search_text="elder")
        m_conflicted = Person(id=uuid.uuid4(), full_name="Biased Intermediary", search_text="biased")

        db.add_all([ego, target, other, m_neutral, m_conflicted])
        db.commit()

        def make_rel(pa, pb, cat, code, strength=3, status="active"):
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

        # M_neutral:
        # Connected to Target: str=4 (0.8)
        r_t_neu = make_rel(target, m_neutral, "social", "friend", 4)
        # Connected to Other: str=3 (0.6)
        r_o_neu = make_rel(other, m_neutral, "social", "friend", 3)

        # M_conflicted:
        # Connected to Target positively
        r_t_conf = make_rel(target, m_conflicted, "social", "friend", 5)
        # Connected to Other positively
        r_o_conf = make_rel(other, m_conflicted, "social", "friend", 4)
        # BUT has active conflict with Other!
        r_o_conf_conflict = make_rel(other, m_conflicted, "conflict", "rival", 4)

        db.add_all([r_t_neu, r_o_neu, r_t_conf, r_o_conf, r_o_conf_conflict])
        db.commit()

        get_graph_store()._last_check = 0.0

        # 1. Validation error: missing other_id in mediate mode
        res_missing = client.post(
            "/api/v1/decision/mediators",
            headers={"Authorization": "Bearer t"},
            json={"mode": "mediate", "target_id": str(target.id)},
        )
        assert res_missing.status_code == 400
        assert "missing_other_id" in res_missing.text

        # 2. Validation error: identical target_id and other_id
        res_same = client.post(
            "/api/v1/decision/mediators",
            headers={"Authorization": "Bearer t"},
            json={"mode": "mediate", "target_id": str(target.id), "other_id": str(target.id)},
        )
        assert res_same.status_code == 400
        assert "identical_persons" in res_same.text

        # 3. Successful mediate run
        res = client.post(
            "/api/v1/decision/mediators",
            headers={"Authorization": "Bearer t"},
            json={"mode": "mediate", "target_id": str(target.id), "other_id": str(other.id)},
        )
        assert res.status_code == 200, res.text
        data = res.json()

        assert data["mode"] == "mediate"
        assert data["target"]["id"] == str(target.id)
        assert data["other"]["id"] == str(other.id)

        candidates = data["candidates"]
        cand_ids = [c["person"]["id"] for c in candidates]
        assert str(m_neutral.id) in cand_ids
        assert str(m_conflicted.id) not in cand_ids, "Mediator with conflict to Other must be excluded"
        assert data["excluded_count"] >= 1

        cand = next(c for c in candidates if c["person"]["id"] == str(m_neutral.id))
        assert cand["tie_to_target"] == 0.8
        assert cand["tie_to_other"] == 0.6
        # Expected score = min(0.8, 0.6) * (0.5 + 0.5 * inf) * (0.5 + 0.5 * rel)
        expected_score = round(0.6 * (0.5 + 0.5 * cand["influence_score"]) * (0.5 + 0.5 * cand["reliability_score"]), 4)
        assert cand["score"] == expected_score

    finally:
        db.close()

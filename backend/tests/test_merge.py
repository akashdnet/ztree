"""Tests for duplicate finder and transactional profile merge (§12.2.4, T11.3)."""

import uuid
from datetime import UTC, datetime
import pytest
from fastapi.testclient import TestClient

from app.core.db import SessionLocal
from app.core.deps import limiter
from app.core.security import create_access_token
from app.main import app
from app.models.group import FamilyGroup, GroupMember
from app.models.institution import Institution, PersonInstitution
from app.models.note import Note, NoteMention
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
        db.query(NoteMention).delete()
        db.query(Note).delete()
        db.query(PersonInstitution).delete()
        db.query(Institution).delete()
        db.query(GroupMember).delete()
        db.query(FamilyGroup).delete()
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


def test_duplicate_candidates_detection():
    """Verify duplicate candidate detection on equal phone and high name similarity + location."""
    headers = create_auth_headers()
    db = SessionLocal()
    try:
        # Pair 1: Equal phone
        p1 = Person(
            id=uuid.uuid4(),
            full_name="Abdur Rahim",
            phones=["+8801711000000"],
            search_text="abdur rahim",
        )
        p2 = Person(
            id=uuid.uuid4(),
            full_name="Rahim Khan",
            phones=["+8801711000000"],
            search_text="rahim khan",
        )

        # Pair 2: High name similarity + same upazila
        p3 = Person(
            id=uuid.uuid4(),
            full_name="Abdur Rahim Khan",
            upazila_id=101,
            search_text="abdur rahim khan",
        )
        p4 = Person(
            id=uuid.uuid4(),
            full_name="Abdur Rahim Kha",
            upazila_id=101,
            search_text="abdur rahim kha",
        )

        db.add_all([p1, p2, p3, p4])
        db.commit()

        res = client.get("/api/v1/intel/duplicates", headers=headers)
        assert res.status_code == 200, res.text
        data = res.json()

        assert data["total"] >= 2
        # Verify phone pair
        phone_match = next((item for item in data["items"] if any(r["code"] == "equal_phone" for r in item["reasons"])), None)
        assert phone_match is not None
        assert phone_match["score"] == 0.95

        # Verify name + upazila pair
        name_match = next((item for item in data["items"] if any(r["code"] == "same_upazila" for r in item["reasons"])), None)
        assert name_match is not None
        assert name_match["score"] >= 0.70
    finally:
        db.close()


def test_transactional_merge_complete_flow():
    """Verify all re-pointing rules: relationships collision, note mentions rewrite, group unique rule, institution links, phones union."""
    headers = create_auth_headers()
    db = SessionLocal()
    try:
        # Create Primary, Secondary, and Third Party
        primary = Person(
            id=uuid.uuid4(),
            full_name="Kamal Hossain",
            occupation="Engineer",
            phones=["+8801711111111"],
            search_text="kamal hossain engineer",
        )
        secondary = Person(
            id=uuid.uuid4(),
            full_name="K. Hossain",
            address_detail="House 5, Road 2, Dhanmondi, Dhaka",
            phones=["+8801722222222"],
            search_text="k hossain dhanmondi",
        )
        third = Person(
            id=uuid.uuid4(),
            full_name="Target Third Party",
            search_text="target third party",
        )
        db.add_all([primary, secondary, third])
        db.commit()

        # 1. Self-loop edge between Primary and Secondary
        p_ps1, p_ps2 = (primary.id, secondary.id) if primary.id < secondary.id else (secondary.id, primary.id)
        r_self = Relationship(
            id=uuid.uuid4(),
            person_a_id=p_ps1,
            person_b_id=p_ps2,
            category="social",
            type_code="friend",
            strength=3,
            status="active",
        )

        # 2. Collision relationship with Third:
        # Primary-Third has strength 2
        p_pt1, p_pt2 = (primary.id, third.id) if primary.id < third.id else (third.id, primary.id)
        r_pt = Relationship(
            id=uuid.uuid4(),
            person_a_id=p_pt1,
            person_b_id=p_pt2,
            category="social",
            type_code="friend",
            strength=2,
            note="Primary note",
            status="active",
        )

        # Secondary-Third has strength 4 and a note
        p_st1, p_st2 = (secondary.id, third.id) if secondary.id < third.id else (third.id, secondary.id)
        r_st = Relationship(
            id=uuid.uuid4(),
            person_a_id=p_st1,
            person_b_id=p_st2,
            category="social",
            type_code="friend",
            strength=4,
            note="Secondary important note",
            status="active",
        )

        db.add_all([r_self, r_pt, r_st])
        db.commit()

        # 3. Direct note for secondary
        n_sec = Note(
            id=uuid.uuid4(),
            person_id=secondary.id,
            body="Direct note on secondary",
            priority="normal",
            category="general",
            rank_ts=datetime.now(UTC),
            search_text="direct note",
        )
        db.add(n_sec)
        db.commit()

        # 4. Note mentioning secondary
        n_mention = Note(
            id=uuid.uuid4(),
            person_id=third.id,
            body=f"Meeting with @[K. Hossain]({secondary.id}) yesterday",
            priority="important",
            category="meeting",
            rank_ts=datetime.now(UTC),
            search_text="meeting yesterday",
        )
        db.add(n_mention)
        db.commit()

        nm = NoteMention(note_id=n_mention.id, person_id=secondary.id)
        db.add(nm)
        db.commit()

        # 5. Group membership in same group tree
        grp_id = uuid.uuid4()
        grp = FamilyGroup(
            id=grp_id,
            root_group_id=grp_id,
            name="Joint Tree",
            kind="friend_gang",
        )
        db.add(grp)
        db.commit()

        gm_prim = GroupMember(id=uuid.uuid4(), group_id=grp.id, root_group_id=grp.id, person_id=primary.id)
        gm_sec = GroupMember(id=uuid.uuid4(), group_id=grp.id, root_group_id=grp.id, person_id=secondary.id)
        db.add_all([gm_prim, gm_sec])
        db.commit()

        # 6. Institution link
        inst = Institution(id=uuid.uuid4(), name="Tech University", type="school", search_text="tech university")
        db.add(inst)
        db.commit()

        pi_prim = PersonInstitution(id=uuid.uuid4(), person_id=primary.id, institution_id=inst.id, is_current=True)
        pi_sec = PersonInstitution(id=uuid.uuid4(), person_id=secondary.id, institution_id=inst.id, is_current=True)
        db.add_all([pi_prim, pi_sec])
        db.commit()

        # Execute Merge API
        res = client.post(
            f"/api/v1/persons/{primary.id}/merge",
            headers=headers,
            json={"secondary_id": str(secondary.id)},
        )
        assert res.status_code == 200, res.text
        mdata = res.json()
        assert mdata["status"] == "merged"

        # Verify in database:
        db.expire_all()

        # 1. Primary has union phones and merged address_detail
        p_refreshed = db.query(Person).filter(Person.id == primary.id).first()
        assert "+8801711111111" in p_refreshed.phones
        assert "+8801722222222" in p_refreshed.phones
        assert p_refreshed.occupation == "Engineer"
        assert p_refreshed.address_detail == "House 5, Road 2, Dhanmondi, Dhaka"

        # 2. Secondary is soft-deleted and marked merged
        s_refreshed = db.query(Person).filter(Person.id == secondary.id).first()
        assert s_refreshed.deleted_at is not None
        assert s_refreshed.merged_into_id == primary.id

        # 3. Relationship collision: Primary-Third has max strength 4 and concatenated notes
        rel_coll = db.query(Relationship).filter(
            Relationship.person_a_id == p_pt1,
            Relationship.person_b_id == p_pt2,
            Relationship.deleted_at.is_(None),
        ).first()
        assert rel_coll is not None
        assert rel_coll.strength == 4
        assert "Primary note" in rel_coll.note
        assert "Secondary important note" in rel_coll.note

        # Self-loop was soft deleted
        r_self_ref = db.query(Relationship).filter(Relationship.id == r_self.id).first()
        assert r_self_ref.deleted_at is not None

        # 4. Direct note was re-pointed
        n_sec_ref = db.query(Note).filter(Note.id == n_sec.id).first()
        assert n_sec_ref.person_id == primary.id

        # 5. Note mention token was rewritten with primary UUID
        n_mention_ref = db.query(Note).filter(Note.id == n_mention.id).first()
        assert str(primary.id) in n_mention_ref.body
        assert str(secondary.id) not in n_mention_ref.body

        # NoteMention row was re-pointed
        nm_ref = db.query(NoteMention).filter(NoteMention.note_id == n_mention.id).first()
        assert nm_ref.person_id == primary.id

        # 6. Group membership: secondary's duplicate in same tree was soft deleted
        gm_sec_ref = db.query(GroupMember).filter(GroupMember.id == gm_sec.id).first()
        assert gm_sec_ref.deleted_at is not None

        # 7. Institution: secondary's duplicate was soft deleted
        pi_sec_ref = db.query(PersonInstitution).filter(PersonInstitution.id == pi_sec.id).first()
        assert pi_sec_ref.deleted_at is not None
    finally:
        db.close()


def test_merge_guards():
    """Verify ego guard and self-merge guard."""
    headers = create_auth_headers()
    db = SessionLocal()
    try:
        ego = Person(id=uuid.uuid4(), full_name="Ego Master", is_self=True, search_text="ego")
        other = Person(id=uuid.uuid4(), full_name="Other Guy", is_self=False, search_text="other")
        db.add_all([ego, other])
        db.commit()

        # Cannot merge self into self
        res1 = client.post(
            f"/api/v1/persons/{other.id}/merge",
            headers=headers,
            json={"secondary_id": str(other.id)},
        )
        assert res1.status_code == 400

        # Cannot merge Ego as secondary
        res2 = client.post(
            f"/api/v1/persons/{other.id}/merge",
            headers=headers,
            json={"secondary_id": str(ego.id)},
        )
        assert res2.status_code == 422
    finally:
        db.close()

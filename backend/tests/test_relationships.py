import json
import uuid
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.core.db import SessionLocal
from app.core.deps import limiter
from app.core.security import create_access_token
from app.main import app
from app.models.institution import PersonInstitution
from app.models.person import Person
from app.models.relationship import Relationship, RelationshipHistory
from app.models.user import User
from app.schemas.person import PersonCreate
from app.services.persons import create_person

client = TestClient(app)

RELATION_TYPES_PATH = (
    Path(__file__).resolve().parent.parent / "app" / "seeds" / "relation_types.json"
)
with open(RELATION_TYPES_PATH, encoding="utf-8") as f:
    CATALOG_RELATION_TYPES = json.load(f)

assert len(CATALOG_RELATION_TYPES) == 32, "Catalog must contain exactly 32 relation types"


@pytest.fixture(autouse=True)
def clean_db():
    limiter.enabled = False
    db = SessionLocal()
    try:
        db.query(RelationshipHistory).delete()
        db.query(Relationship).delete()
        db.query(PersonInstitution).delete()
        db.query(Person).delete()
        db.query(User).delete()
        db.commit()
    finally:
        db.close()


@pytest.fixture
def auth_headers():
    db = SessionLocal()
    try:
        user = User(
            username="relowner",
            password_hash="argon2id$testhash",
            failed_logins=0,
            locked_until=None,
        )
        db.add(user)
        db.flush()

        ego = create_person(
            PersonCreate(
                full_name="মূল ব্যবহারকারী",
                gender="male",
                is_self=True,
            ),
            db,
        )
        db.commit()
        ego_id = ego.id
        token = create_access_token(user.id, user.username)
        headers = {"Authorization": f"Bearer {token}"}
        return headers, user, ego_id
    finally:
        db.close()


def create_test_person(full_name: str, db=None) -> Person:
    should_close = False
    if db is None:
        db = SessionLocal()
        should_close = True
    try:
        p = create_person(
            PersonCreate(
                full_name=full_name,
                gender="male",
                is_self=False,
            ),
            db,
        )
        return p
    finally:
        if should_close:
            db.close()


# ---------------------------------------------------------------------------
# 1. Swap & Inverse Correctness for EVERY type in relation_types catalog
#    (Parametrized over all 32 catalog codes)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "rel_meta",
    CATALOG_RELATION_TYPES,
    ids=[t["code"] for t in CATALOG_RELATION_TYPES],
)
def test_swap_and_inverse_correctness_all_catalog_types(auth_headers, rel_meta):
    headers, _, _ = auth_headers
    db = SessionLocal()
    try:
        code = rel_meta["code"]
        expected_inverse = rel_meta["inverse_code"] or (code if rel_meta["is_symmetric"] else code)
        expected_category = rel_meta["category"]

        # --- Direction 1: Natural order (person_x_id < person_y_id) ---
        p1 = create_test_person(f"ব্যক্তি ১ ({code})", db)
        p2 = create_test_person(f"ব্যক্তি ২ ({code})", db)
        smaller_p = p1 if p1.id < p2.id else p2
        larger_p = p2 if p1.id < p2.id else p1

        res_dir1 = client.post(
            "/relationships",
            json={
                "person_x_id": str(smaller_p.id),
                "person_y_id": str(larger_p.id),
                "type_code_x_to_y": code,
                "strength": 4,
                "custom_label": "কাস্টম লেবেল",
                "note": "পরীক্ষামূলক সম্পর্ক",
            },
            headers=headers,
        )
        assert res_dir1.status_code == 201, (
            f"Failed creating natural order for {code}: {res_dir1.text}"
        )
        data1 = res_dir1.json()

        # Check DB canonical storage: person_a_id < person_b_id
        rel1 = db.query(Relationship).filter(Relationship.id == uuid.UUID(data1["id"])).first()
        assert rel1 is not None
        assert rel1.person_a_id < rel1.person_b_id
        assert rel1.person_a_id == smaller_p.id
        assert rel1.person_b_id == larger_p.id
        assert rel1.type_code == code
        assert rel1.category == expected_category

        # Perspective from Person X (smaller_p)
        assert data1["my_role"] == code
        assert data1["their_role"] == expected_inverse
        assert data1["other_person"]["id"] == str(larger_p.id)

        # Perspective from Person Y (larger_p) via explicit perspective parameter
        res_p2_view = client.get(
            f"/relationships/{rel1.id}?perspective_person_id={larger_p.id}",
            headers=headers,
        )
        assert res_p2_view.status_code == 200
        p2_data = res_p2_view.json()
        assert p2_data["my_role"] == expected_inverse
        assert p2_data["their_role"] == code
        assert p2_data["other_person"]["id"] == str(smaller_p.id)

        # Perspectives from /persons/{id}/relationships listing
        res_list_p1 = client.get(f"/persons/{smaller_p.id}/relationships", headers=headers)
        assert res_list_p1.status_code == 200
        item1 = next((r for r in res_list_p1.json() if r["id"] == str(rel1.id)), None)
        assert item1 is not None
        assert item1["my_role"] == code
        assert item1["their_role"] == expected_inverse
        assert item1["other_person"]["id"] == str(larger_p.id)

        res_list_p2 = client.get(f"/persons/{larger_p.id}/relationships", headers=headers)
        assert res_list_p2.status_code == 200
        item2 = next((r for r in res_list_p2.json() if r["id"] == str(rel1.id)), None)
        assert item2 is not None
        assert item2["my_role"] == expected_inverse
        assert item2["their_role"] == code
        assert item2["other_person"]["id"] == str(smaller_p.id)

        # --- Direction 2: Inverted order requiring SWAP (person_x_id > person_y_id) ---
        p3 = create_test_person(f"ব্যক্তি ৩ ({code})", db)
        p4 = create_test_person(f"ব্যক্তি ৪ ({code})", db)
        smaller_p2 = p3 if p3.id < p4.id else p4
        larger_p2 = p4 if p3.id < p4.id else p3

        # Call with larger person as X and smaller person as Y
        res_dir2 = client.post(
            "/relationships",
            json={
                "person_x_id": str(larger_p2.id),
                "person_y_id": str(smaller_p2.id),
                "type_code_x_to_y": code,
                "strength": 5,
            },
            headers=headers,
        )
        assert res_dir2.status_code == 201, (
            f"Failed creating swapped order for {code}: {res_dir2.text}"
        )
        data2 = res_dir2.json()

        # Canonical storage verification: person_a_id must still be < person_b_id
        rel2 = db.query(Relationship).filter(Relationship.id == uuid.UUID(data2["id"])).first()
        assert rel2 is not None
        assert rel2.person_a_id < rel2.person_b_id
        assert rel2.person_a_id == smaller_p2.id
        assert rel2.person_b_id == larger_p2.id
        # In DB, person_a_id is smaller_p2, so stored type_code is what smaller_p2 is to larger_p2
        assert rel2.type_code == expected_inverse

        # But response returned to caller is from perspective of person_x (larger_p2):
        assert data2["my_role"] == code
        assert data2["their_role"] == expected_inverse
        assert data2["other_person"]["id"] == str(smaller_p2.id)

        # Perspective from Person Y (smaller_p2):
        res_p3_view = client.get(
            f"/relationships/{rel2.id}?perspective_person_id={smaller_p2.id}",
            headers=headers,
        )
        assert res_p3_view.status_code == 200
        p3_data = res_p3_view.json()
        assert p3_data["my_role"] == expected_inverse
        assert p3_data["their_role"] == code
        assert p3_data["other_person"]["id"] == str(larger_p2.id)

        # Listing perspective for larger_p2:
        res_list_larger = client.get(f"/persons/{larger_p2.id}/relationships", headers=headers)
        assert res_list_larger.status_code == 200
        item_l = next((r for r in res_list_larger.json() if r["id"] == str(rel2.id)), None)
        assert item_l is not None
        assert item_l["my_role"] == code
        assert item_l["their_role"] == expected_inverse

        # Listing perspective for smaller_p2:
        res_list_smaller = client.get(f"/persons/{smaller_p2.id}/relationships", headers=headers)
        assert res_list_smaller.status_code == 200
        item_s = next((r for r in res_list_smaller.json() if r["id"] == str(rel2.id)), None)
        assert item_s is not None
        assert item_s["my_role"] == expected_inverse
        assert item_s["their_role"] == code
    finally:
        db.close()


# ---------------------------------------------------------------------------
# 2. Multi-category relationships on the same person pair
# ---------------------------------------------------------------------------


def test_multi_category_relationships_on_same_pair(auth_headers):
    headers, _, _ = auth_headers
    db = SessionLocal()
    try:
        p1 = create_test_person("হাসান মাহমুদ", db)
        p2 = create_test_person("রফিকুল ইসলাম", db)

        # Add 4 relationships across different categories between the SAME pair:
        # 1. Social: friend
        res1 = client.post(
            "/relationships",
            json={
                "person_x_id": str(p1.id),
                "person_y_id": str(p2.id),
                "type_code_x_to_y": "friend",
                "strength": 4,
                "custom_label": "বিশ্ববিদ্যালয়ের বন্ধু",
            },
            headers=headers,
        )
        assert res1.status_code == 201

        # 2. Business: partner
        res2 = client.post(
            "/relationships",
            json={
                "person_x_id": str(p1.id),
                "person_y_id": str(p2.id),
                "type_code_x_to_y": "partner",
                "strength": 5,
                "note": "যৌথ ব্যবসার অংশীদার",
            },
            headers=headers,
        )
        assert res2.status_code == 201

        # 3. Power: patron (p1 is patron to p2)
        res3 = client.post(
            "/relationships",
            json={
                "person_x_id": str(p1.id),
                "person_y_id": str(p2.id),
                "type_code_x_to_y": "patron",
                "strength": 3,
            },
            headers=headers,
        )
        assert res3.status_code == 201

        # 4. Conflict: rival
        res4 = client.post(
            "/relationships",
            json={
                "person_x_id": str(p1.id),
                "person_y_id": str(p2.id),
                "type_code_x_to_y": "rival",
                "strength": 2,
            },
            headers=headers,
        )
        assert res4.status_code == 201

        # Listing all relationships for p1: all 4 must be returned
        res_all = client.get(f"/persons/{p1.id}/relationships", headers=headers)
        assert res_all.status_code == 200
        all_rels = res_all.json()
        assert len(all_rels) == 4

        # Filter by category
        res_social = client.get(f"/persons/{p1.id}/relationships?category=social", headers=headers)
        assert res_social.status_code == 200
        social_items = res_social.json()
        assert len(social_items) == 1
        assert social_items[0]["type_code"] == "friend"

        res_biz = client.get(f"/persons/{p1.id}/relationships?category=business", headers=headers)
        assert res_biz.status_code == 200
        biz_items = res_biz.json()
        assert len(biz_items) == 1
        assert biz_items[0]["type_code"] == "partner"

        res_power = client.get(f"/persons/{p1.id}/relationships?category=power", headers=headers)
        assert res_power.status_code == 200
        power_items = res_power.json()
        assert len(power_items) == 1
        assert power_items[0]["my_role"] == "patron"

        res_conflict = client.get(
            f"/persons/{p1.id}/relationships?category=conflict", headers=headers
        )
        assert res_conflict.status_code == 200
        conflict_items = res_conflict.json()
        assert len(conflict_items) == 1
        assert conflict_items[0]["type_code"] == "rival"

        # Grouped listing
        res_grouped = client.get(f"/persons/{p1.id}/relationships?grouped=true", headers=headers)
        assert res_grouped.status_code == 200
        grouped = res_grouped.json()
        assert len(grouped["social"]) == 1
        assert len(grouped["business"]) == 1
        assert len(grouped["power"]) == 1
        assert len(grouped["conflict"]) == 1
        assert len(grouped["family"]) == 0

        # Sort order by strength descending
        res_sorted = client.get(
            f"/persons/{p1.id}/relationships?sort_by=strength&sort_order=desc",
            headers=headers,
        )
        assert res_sorted.status_code == 200
        strengths = [r["strength"] for r in res_sorted.json()]
        assert strengths == [5, 4, 3, 2]
    finally:
        db.close()


# ---------------------------------------------------------------------------
# 3. Uniqueness enforcement on active duplicate types for same pair (409)
# ---------------------------------------------------------------------------


def test_uniqueness_enforcement_and_validations(auth_headers):
    headers, _, _ = auth_headers
    db = SessionLocal()
    try:
        p1 = create_test_person("আরিফুর রহমান", db)
        p2 = create_test_person("শাকিল আহমেদ", db)

        # 1. Self relationship rejected with 422
        res_self = client.post(
            "/relationships",
            json={
                "person_x_id": str(p1.id),
                "person_y_id": str(p1.id),
                "type_code_x_to_y": "friend",
            },
            headers=headers,
        )
        assert res_self.status_code == 422
        assert res_self.json()["error"]["code"] == "self_relationship"

        # 2. Non-existent person rejected with 404
        res_missing = client.post(
            "/relationships",
            json={
                "person_x_id": str(uuid.uuid4()),
                "person_y_id": str(p2.id),
                "type_code_x_to_y": "friend",
            },
            headers=headers,
        )
        assert res_missing.status_code == 404
        assert res_missing.json()["error"]["code"] == "person_not_found"

        # 3. Invalid relation type rejected with 422
        res_invalid_type = client.post(
            "/relationships",
            json={
                "person_x_id": str(p1.id),
                "person_y_id": str(p2.id),
                "type_code_x_to_y": "invalid_code_123",
            },
            headers=headers,
        )
        assert res_invalid_type.status_code == 422
        assert res_invalid_type.json()["error"]["code"] == "invalid_relation_type"

        # 4. Valid symmetric relationship creation
        res_ok = client.post(
            "/relationships",
            json={
                "person_x_id": str(p1.id),
                "person_y_id": str(p2.id),
                "type_code_x_to_y": "friend",
            },
            headers=headers,
        )
        assert res_ok.status_code == 201

        # 5. Duplicate in same direction returns 409
        res_dup1 = client.post(
            "/relationships",
            json={
                "person_x_id": str(p1.id),
                "person_y_id": str(p2.id),
                "type_code_x_to_y": "friend",
            },
            headers=headers,
        )
        assert res_dup1.status_code == 409
        assert res_dup1.json()["error"]["code"] == "relationship_exists"

        # 6. Duplicate in reverse direction returns 409
        res_dup2 = client.post(
            "/relationships",
            json={
                "person_x_id": str(p2.id),
                "person_y_id": str(p1.id),
                "type_code_x_to_y": "friend",
            },
            headers=headers,
        )
        assert res_dup2.status_code == 409
        assert res_dup2.json()["error"]["code"] == "relationship_exists"

        # 7. Asymmetric duplicate check:
        # P1 is boss of P2
        res_boss = client.post(
            "/relationships",
            json={
                "person_x_id": str(p1.id),
                "person_y_id": str(p2.id),
                "type_code_x_to_y": "boss",
            },
            headers=headers,
        )
        assert res_boss.status_code == 201
        boss_rel_id = res_boss.json()["id"]

        # Attempt P1 is boss of P2 again -> 409
        res_boss_dup = client.post(
            "/relationships",
            json={
                "person_x_id": str(p1.id),
                "person_y_id": str(p2.id),
                "type_code_x_to_y": "boss",
            },
            headers=headers,
        )
        assert res_boss_dup.status_code == 409
        assert res_boss_dup.json()["error"]["code"] == "relationship_exists"

        # Attempt P2 is subordinate to P1 (which canonicalizes to identical pair & type) -> 409
        res_sub_dup = client.post(
            "/relationships",
            json={
                "person_x_id": str(p2.id),
                "person_y_id": str(p1.id),
                "type_code_x_to_y": "subordinate",
            },
            headers=headers,
        )
        assert res_sub_dup.status_code == 409
        assert res_sub_dup.json()["error"]["code"] == "relationship_exists"

        # 8. Soft-delete allows re-creating the same type
        res_del = client.delete(f"/relationships/{boss_rel_id}", headers=headers)
        assert res_del.status_code == 204

        res_recreate = client.post(
            "/relationships",
            json={
                "person_x_id": str(p1.id),
                "person_y_id": str(p2.id),
                "type_code_x_to_y": "boss",
            },
            headers=headers,
        )
        assert res_recreate.status_code == 201

        # 9. Restoring the old deleted relationship when an active one exists returns 409
        res_restore_conflict = client.post(
            f"/relationships/{boss_rel_id}/restore",
            headers=headers,
        )
        assert res_restore_conflict.status_code == 409
        assert res_restore_conflict.json()["error"]["code"] == "relationship_exists"
    finally:
        db.close()


# ---------------------------------------------------------------------------
# 4. Relationship history rows on create, status change, strength change,
#    soft-delete, and restore
# ---------------------------------------------------------------------------


def test_relationship_history_logging(auth_headers):
    headers, _, _ = auth_headers
    db = SessionLocal()
    try:
        p1 = create_test_person("সোহেল রানা", db)
        p2 = create_test_person("কামাল হোসেন", db)

        # 1. Create -> logs "created"
        res = client.post(
            "/relationships",
            json={
                "person_x_id": str(p1.id),
                "person_y_id": str(p2.id),
                "type_code_x_to_y": "colleague",
                "strength": 3,
                "status": "active",
            },
            headers=headers,
        )
        assert res.status_code == 201
        rel_id = res.json()["id"]

        res_h1 = client.get(f"/relationships/{rel_id}/history", headers=headers)
        assert res_h1.status_code == 200
        h1 = res_h1.json()
        assert len(h1) == 1
        assert h1[0]["field"] == "created"
        assert h1[0]["old_value"] is None
        assert h1[0]["new_value"] == "colleague"

        # 2. Update note and label only -> does NOT add status/strength history
        res_patch_meta = client.patch(
            f"/relationships/{rel_id}",
            json={"custom_label": "অফিস কলিগ", "note": "প্রজেক্ট পার্টনার"},
            headers=headers,
        )
        assert res_patch_meta.status_code == 200
        res_h2 = client.get(f"/relationships/{rel_id}/history", headers=headers)
        assert len(res_h2.json()) == 1

        # 3. Update strength (3 -> 5) -> logs "strength"
        res_patch_str = client.patch(
            f"/relationships/{rel_id}",
            json={"strength": 5},
            headers=headers,
        )
        assert res_patch_str.status_code == 200
        res_h3 = client.get(f"/relationships/{rel_id}/history", headers=headers)
        h3 = res_h3.json()
        assert len(h3) == 2
        assert h3[1]["field"] == "strength"
        assert h3[1]["old_value"] == "3"
        assert h3[1]["new_value"] == "5"

        # 4. Update status ("active" -> "strained") -> logs "status"
        res_patch_stat = client.patch(
            f"/relationships/{rel_id}",
            json={"status": "strained"},
            headers=headers,
        )
        assert res_patch_stat.status_code == 200
        res_h4 = client.get(f"/relationships/{rel_id}/history", headers=headers)
        h4 = res_h4.json()
        assert len(h4) == 3
        assert h4[2]["field"] == "status"
        assert h4[2]["old_value"] == "active"
        assert h4[2]["new_value"] == "strained"

        # 5. Update both status and strength simultaneously
        res_patch_both = client.patch(
            f"/relationships/{rel_id}",
            json={"status": "ended", "strength": 1},
            headers=headers,
        )
        assert res_patch_both.status_code == 200
        res_h5 = client.get(f"/relationships/{rel_id}/history", headers=headers)
        h5 = res_h5.json()
        assert len(h5) == 5
        fields_recorded = [h["field"] for h in h5[3:5]]
        assert "status" in fields_recorded
        assert "strength" in fields_recorded

        # 6. Soft-delete -> logs "deleted"
        res_del = client.delete(f"/relationships/{rel_id}", headers=headers)
        assert res_del.status_code == 204

        res_h6 = client.get(f"/relationships/{rel_id}/history", headers=headers)
        h6 = res_h6.json()
        assert len(h6) == 6
        assert h6[-1]["field"] == "deleted"
        assert h6[-1]["new_value"] == "ended"

        # 7. Restore -> logs "restored"
        res_restore = client.post(f"/relationships/{rel_id}/restore", headers=headers)
        assert res_restore.status_code == 200

        res_h7 = client.get(f"/relationships/{rel_id}/history", headers=headers)
        h7 = res_h7.json()
        assert len(h7) == 7
        assert h7[-1]["field"] == "restored"
        assert h7[-1]["new_value"] == "ended"

        # Chronological timestamps check
        for i in range(len(h7) - 1):
            assert h7[i]["at"] <= h7[i + 1]["at"]
    finally:
        db.close()


# ---------------------------------------------------------------------------
# 5. Soft-delete cascade and restore
# ---------------------------------------------------------------------------


def test_soft_delete_and_restore_direct(auth_headers):
    """Direct soft delete and restore of relationship entity."""
    headers, _, _ = auth_headers
    db = SessionLocal()
    try:
        p1 = create_test_person("জাফর ইকবাল", db)
        p2 = create_test_person("মুহম্মদ জাফর", db)

        res = client.post(
            "/relationships",
            json={
                "person_x_id": str(p1.id),
                "person_y_id": str(p2.id),
                "type_code_x_to_y": "friend",
            },
            headers=headers,
        )
        rel_id = res.json()["id"]

        # Active initially
        res_get1 = client.get(f"/relationships/{rel_id}", headers=headers)
        assert res_get1.status_code == 200

        # Soft delete
        res_del = client.delete(f"/relationships/{rel_id}", headers=headers)
        assert res_del.status_code == 204

        # Not found in single get
        res_get_del = client.get(f"/relationships/{rel_id}", headers=headers)
        assert res_get_del.status_code == 404

        # Not returned in person relationships list
        res_list = client.get(f"/persons/{p1.id}/relationships", headers=headers)
        assert res_list.status_code == 200
        assert len(res_list.json()) == 0

        # Restore
        res_rest = client.post(f"/relationships/{rel_id}/restore", headers=headers)
        assert res_rest.status_code == 200

        # Found again
        res_get2 = client.get(f"/relationships/{rel_id}", headers=headers)
        assert res_get2.status_code == 200

        # Returned in person relationships list again
        res_list2 = client.get(f"/persons/{p1.id}/relationships", headers=headers)
        assert len(res_list2.json()) == 1
    finally:
        db.close()


def test_person_delete_cascades_to_relationships_and_restores(auth_headers):
    """Soft deleting a person cascades to their relationships, and restoring reverses it."""
    headers, _, _ = auth_headers
    db = SessionLocal()
    try:
        pa = create_test_person("পার্সন এ", db)
        pb = create_test_person("পার্সন বি", db)
        pc = create_test_person("পার্সন সি", db)

        # Create 3 relationships:
        # A-B, A-C, B-C
        res_ab = client.post(
            "/relationships",
            json={
                "person_x_id": str(pa.id),
                "person_y_id": str(pb.id),
                "type_code_x_to_y": "friend",
            },
            headers=headers,
        )
        rel_ab_id = uuid.UUID(res_ab.json()["id"])

        res_ac = client.post(
            "/relationships",
            json={
                "person_x_id": str(pa.id),
                "person_y_id": str(pc.id),
                "type_code_x_to_y": "colleague",
            },
            headers=headers,
        )
        rel_ac_id = uuid.UUID(res_ac.json()["id"])

        res_bc = client.post(
            "/relationships",
            json={
                "person_x_id": str(pb.id),
                "person_y_id": str(pc.id),
                "type_code_x_to_y": "neighbor",
            },
            headers=headers,
        )
        rel_bc_id = uuid.UUID(res_bc.json()["id"])

        # 1. Soft-delete PA
        res_del_pa = client.delete(f"/persons/{pa.id}", headers=headers)
        assert res_del_pa.status_code == 204

        # Check DB states
        rel_ab = db.query(Relationship).filter(Relationship.id == rel_ab_id).first()
        rel_ac = db.query(Relationship).filter(Relationship.id == rel_ac_id).first()
        rel_bc = db.query(Relationship).filter(Relationship.id == rel_bc_id).first()

        assert rel_ab.deleted_at is not None, "rel_ab should be soft-deleted by PA cascade"
        assert rel_ac.deleted_at is not None, "rel_ac should be soft-deleted by PA cascade"
        assert rel_bc.deleted_at is None, "rel_bc should remain active"

        # Check history has 'deleted' for cascaded relationships
        hist_ab = client.get(f"/relationships/{rel_ab_id}/history", headers=headers).json()
        assert hist_ab[-1]["field"] == "deleted"

        # From PB's perspective: only rel_bc is returned
        res_pb_rels = client.get(f"/persons/{pb.id}/relationships", headers=headers)
        assert res_pb_rels.status_code == 200
        pb_items = res_pb_rels.json()
        assert len(pb_items) == 1
        assert pb_items[0]["id"] == str(rel_bc_id)

        # 2. Restore PA
        res_res_pa = client.post(f"/persons/{pa.id}/restore", headers=headers)
        assert res_res_pa.status_code == 200

        db.expire_all()
        rel_ab = db.query(Relationship).filter(Relationship.id == rel_ab_id).first()
        rel_ac = db.query(Relationship).filter(Relationship.id == rel_ac_id).first()

        assert rel_ab.deleted_at is None, "rel_ab should be restored with PA"
        assert rel_ac.deleted_at is None, "rel_ac should be restored with PA"

        # Check history has 'restored' for un-cascaded relationships
        hist_ab_after = client.get(f"/relationships/{rel_ab_id}/history", headers=headers).json()
        assert hist_ab_after[-1]["field"] == "restored"

        # From PB's perspective: both rel_bc and rel_ab are now returned
        res_pb_rels_after = client.get(f"/persons/{pb.id}/relationships", headers=headers)
        assert res_pb_rels_after.status_code == 200
        pb_ids = [r["id"] for r in res_pb_rels_after.json()]
        assert str(rel_ab_id) in pb_ids
        assert str(rel_bc_id) in pb_ids
    finally:
        db.close()


def test_restore_relationship_fails_if_participant_deleted(auth_headers):
    """Restoring a relationship directly fails if one or both participants are deleted."""
    headers, _, _ = auth_headers
    db = SessionLocal()
    try:
        p1 = create_test_person("ব্যক্তি ক", db)
        p2 = create_test_person("ব্যক্তি খ", db)

        res = client.post(
            "/relationships",
            json={
                "person_x_id": str(p1.id),
                "person_y_id": str(p2.id),
                "type_code_x_to_y": "friend",
            },
            headers=headers,
        )
        rel_id = res.json()["id"]

        # Soft delete relationship
        client.delete(f"/relationships/{rel_id}", headers=headers)

        # Soft delete person p2
        client.delete(f"/persons/{p2.id}", headers=headers)

        # Attempt to restore relationship -> 409 Conflict (participant_deleted)
        res_restore = client.post(f"/relationships/{rel_id}/restore", headers=headers)
        assert res_restore.status_code == 409
        assert res_restore.json()["error"]["code"] == "participant_deleted"
    finally:
        db.close()


# ---------------------------------------------------------------------------
# 6. Verify quick-add with relationship in single transaction
# ---------------------------------------------------------------------------


def test_quick_add_with_relationship_single_transaction_success(auth_headers):
    headers, _, ego_id = auth_headers
    db = SessionLocal()
    try:
        payload = {
            "full_name": "কুইক ফ্রেন্ড",
            "phone": "01799887766",
            "rel_target_id": str(ego_id),
            "rel_type_code": "friend",
        }
        res = client.post("/persons/quick-add", json=payload, headers=headers)
        assert res.status_code == 201
        new_person_id = uuid.UUID(res.json()["id"])

        # Check person in DB
        person = db.query(Person).filter(Person.id == new_person_id).first()
        assert person is not None
        assert person.full_name == "কুইক ফ্রেন্ড"

        # Check relationship from ego perspective
        res_ego_rels = client.get(f"/persons/{ego_id}/relationships", headers=headers)
        assert res_ego_rels.status_code == 200
        ego_rels = res_ego_rels.json()
        match = next((r for r in ego_rels if r["other_person"]["id"] == str(new_person_id)), None)
        assert match is not None
        assert match["my_role"] == "friend"
        assert match["their_role"] == "friend"

        # Check from new person perspective
        res_new_rels = client.get(f"/persons/{new_person_id}/relationships", headers=headers)
        assert res_new_rels.status_code == 200
        new_rels = res_new_rels.json()
        assert len(new_rels) == 1
        assert new_rels[0]["other_person"]["id"] == str(ego_id)
        assert new_rels[0]["my_role"] == "friend"
        assert new_rels[0]["their_role"] == "friend"
    finally:
        db.close()


def test_quick_add_with_asymmetric_relationship(auth_headers):
    headers, _, ego_id = auth_headers
    db = SessionLocal()
    try:
        # Quick-add an employee where new person is subordinate to ego
        payload = {
            "full_name": "অফিস সহকারী",
            "rel_target_id": str(ego_id),
            "rel_type_code": "subordinate",
        }
        res = client.post("/persons/quick-add", json=payload, headers=headers)
        assert res.status_code == 201
        new_person_id = uuid.UUID(res.json()["id"])

        # From Ego perspective: ego is boss to new person
        res_ego_rels = client.get(f"/persons/{ego_id}/relationships", headers=headers)
        assert res_ego_rels.status_code == 200
        match = next(
            (r for r in res_ego_rels.json() if r["other_person"]["id"] == str(new_person_id)), None
        )
        assert match is not None
        assert match["my_role"] == "boss"
        assert match["their_role"] == "subordinate"

        # From new person perspective: new person is subordinate to ego
        res_new_rels = client.get(f"/persons/{new_person_id}/relationships", headers=headers)
        assert res_new_rels.status_code == 200
        new_match = res_new_rels.json()[0]
        assert new_match["my_role"] == "subordinate"
        assert new_match["their_role"] == "boss"
    finally:
        db.close()


def test_quick_add_atomic_rollback_on_relationship_failure(auth_headers):
    headers, _, ego_id = auth_headers
    db = SessionLocal()
    try:
        count_before = db.query(Person).count()

        # 1. Non-existent rel_target_id should fail and NOT create person
        bad_target_payload = {
            "full_name": "ব্যর্থ ব্যক্তি ১",
            "rel_target_id": str(uuid.uuid4()),
            "rel_type_code": "friend",
        }
        res1 = client.post("/persons/quick-add", json=bad_target_payload, headers=headers)
        assert res1.status_code == 404
        assert res1.json()["error"]["code"] == "target_person_not_found"
        assert db.query(Person).count() == count_before

        # 2. Invalid relation type code should fail and NOT create person
        bad_type_payload = {
            "full_name": "ব্যর্থ ব্যক্তি ২",
            "rel_target_id": str(ego_id),
            "rel_type_code": "completely_invalid_type",
        }
        res2 = client.post("/persons/quick-add", json=bad_type_payload, headers=headers)
        assert res2.status_code == 422
        assert res2.json()["error"]["code"] == "invalid_relation_type"
        assert db.query(Person).count() == count_before

        # 3. Incomplete spec (missing rel_type_code)
        incomplete_payload1 = {
            "full_name": "ব্যর্থ ব্যক্তি ৩",
            "rel_target_id": str(ego_id),
        }
        res3 = client.post("/persons/quick-add", json=incomplete_payload1, headers=headers)
        assert res3.status_code == 422
        assert res3.json()["error"]["code"] == "incomplete_relationship_spec"
        assert db.query(Person).count() == count_before

        # 4. Incomplete spec (missing rel_target_id)
        incomplete_payload2 = {
            "full_name": "ব্যর্থ ব্যক্তি ৪",
            "rel_type_code": "friend",
        }
        res4 = client.post("/persons/quick-add", json=incomplete_payload2, headers=headers)
        assert res4.status_code == 422
        assert res4.json()["error"]["code"] == "incomplete_relationship_spec"
        assert db.query(Person).count() == count_before
    finally:
        db.close()

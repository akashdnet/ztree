import pytest
from fastapi.testclient import TestClient

from app.core.db import SessionLocal
from app.core.deps import limiter
from app.core.security import create_access_token
from app.main import app
from app.models.group import FamilyGroup, GroupLink, GroupMember
from app.models.person import Person
from app.models.relationship import Relationship, RelationshipHistory
from app.models.user import User
from app.schemas.person import PersonCreate
from app.schemas.relationship import RelationshipCreate
from app.services.persons import create_person
from app.services.relationships import create_relationship

client = TestClient(app)


@pytest.fixture(autouse=True)
def clean_db():
    limiter.enabled = False
    db = SessionLocal()
    try:
        db.query(GroupLink).delete()
        db.query(GroupMember).delete()
        db.query(FamilyGroup).delete()
        db.query(RelationshipHistory).delete()
        db.query(Relationship).delete()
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
            username="groupowner",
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
        return create_person(
            PersonCreate(
                full_name=full_name,
                gender="male",
                is_self=False,
            ),
            db,
        )
    finally:
        if should_close:
            db.close()


# ---------------------------------------------------------------------------
# 1. Family validation accept/reject matrix (§12.1)
# ---------------------------------------------------------------------------


def test_family_validation_empty_and_non_empty_matrix(auth_headers):
    """Test family validation rules (§12.1) across empty/non-empty trees and non-family groups."""
    headers, _, ego_id = auth_headers
    db = SessionLocal()
    try:
        p_with_family = create_test_person("পারিবারিক ব্যক্তি", db)
        p_child = create_test_person("সন্তান ব্যক্তি", db)
        stranger = create_test_person("সম্পর্কহীন অপরিচিত", db)
        friend_person = create_test_person("বন্ধু ব্যক্তি", db)

        # Give p_with_family a family relationship with p_child (outside the group tree)
        create_relationship(
            RelationshipCreate(
                person_x_id=p_with_family.id,
                person_y_id=p_child.id,
                type_code_x_to_y="parent",
            ),
            db,
        )

        # Give stranger only a non-family (social) relationship with ego
        create_relationship(
            RelationshipCreate(
                person_x_id=ego_id,
                person_y_id=friend_person.id,
                type_code_x_to_y="friend",
            ),
            db,
        )

        # --- A. Empty Family Group Matrix ---
        res_g1 = client.post(
            "/groups", json={"name": "গাঙ্গুলী পরিবার ১", "kind": "family"}, headers=headers
        )
        assert res_g1.status_code == 201
        g1_id = res_g1.json()["id"]

        # Case A1: Stranger with no family relationship anywhere rejected with 422 not_family_related
        res_stranger_empty = client.post(
            f"/groups/{g1_id}/members",
            json={"person_id": str(stranger.id)},
            headers=headers,
        )
        assert res_stranger_empty.status_code == 422
        assert res_stranger_empty.json()["error"]["code"] == "not_family_related"

        # Case A2: Person who has >=1 active family relationship anywhere can seed empty family group
        res_p_fam_seed = client.post(
            f"/groups/{g1_id}/members",
            json={"person_id": str(p_with_family.id), "role_label": "প্রতিষ্ঠাতা"},
            headers=headers,
        )
        assert res_p_fam_seed.status_code == 201

        # Case A3: Ego (is_self) can seed another empty family group
        res_g2 = client.post(
            "/groups", json={"name": "গাঙ্গুলী পরিবার ২", "kind": "family"}, headers=headers
        )
        g2_id = res_g2.json()["id"]
        res_ego_seed = client.post(
            f"/groups/{g2_id}/members",
            json={"person_id": str(ego_id), "role_label": "কর্তা"},
            headers=headers,
        )
        assert res_ego_seed.status_code == 201

        # --- B. Non-Empty Family Group Matrix ---
        # g1 currently contains [p_with_family].
        # Case B1: p_child has active family relation ('child') with p_with_family -> adding succeeds
        res_add_child = client.post(
            f"/groups/{g1_id}/members",
            json={"person_id": str(p_child.id), "role_label": "সন্তান"},
            headers=headers,
        )
        assert res_add_child.status_code == 201

        # Case B2: friend_person has social relation (friend) with ego, but NO family relation to any member of g1
        res_add_friend = client.post(
            f"/groups/{g1_id}/members",
            json={"person_id": str(friend_person.id)},
            headers=headers,
        )
        assert res_add_friend.status_code == 422
        assert res_add_friend.json()["error"]["code"] == "not_family_related"

        # Case B3: stranger has NO family relation to any member of g1 -> rejected
        res_add_stranger = client.post(
            f"/groups/{g1_id}/members",
            json={"person_id": str(stranger.id)},
            headers=headers,
        )
        assert res_add_stranger.status_code == 422
        assert res_add_stranger.json()["error"]["code"] == "not_family_related"

        # Case B4: If relation to tree member is strained or active:
        # Create cousin relationship between stranger and p_child
        create_relationship(
            RelationshipCreate(
                person_x_id=stranger.id,
                person_y_id=p_child.id,
                type_code_x_to_y="cousin",
                status="active",
            ),
            db,
        )
        # Now stranger has active family relationship to p_child -> adding succeeds!
        res_add_cousin = client.post(
            f"/groups/{g1_id}/members",
            json={"person_id": str(stranger.id), "role_label": "চাচাতো ভাই"},
            headers=headers,
        )
        assert res_add_cousin.status_code == 201

        # --- C. Political Circle & Friend Gang Matrix (No family restrictions) ---
        new_stranger = create_test_person("সম্পূর্ণ বহিরাগত", db)

        res_pol = client.post(
            "/groups", json={"name": "জনতা ফ্রন্ট", "kind": "political_circle"}, headers=headers
        )
        assert res_pol.status_code == 201
        pol_id = res_pol.json()["id"]

        res_pol_add = client.post(
            f"/groups/{pol_id}/members",
            json={"person_id": str(new_stranger.id), "role_label": "সদস্য"},
            headers=headers,
        )
        assert res_pol_add.status_code == 201

        res_gang = client.post(
            "/groups", json={"name": "স্কুল গ্যাং", "kind": "friend_gang"}, headers=headers
        )
        assert res_gang.status_code == 201
        gang_id = res_gang.json()["id"]

        res_gang_add = client.post(
            f"/groups/{gang_id}/members",
            json={"person_id": str(new_stranger.id), "role_label": "বন্ধু"},
            headers=headers,
        )
        assert res_gang_add.status_code == 201
    finally:
        db.close()


# ---------------------------------------------------------------------------
# 2. Unique-per-tree constraint
# ---------------------------------------------------------------------------


def test_unique_per_tree_constraint(auth_headers):
    """A person has at most one direct membership per group tree (§5.2)."""
    headers, _, ego_id = auth_headers
    db = SessionLocal()
    try:
        p1 = create_test_person("বংশধর এক", db)
        create_relationship(
            RelationshipCreate(person_x_id=ego_id, person_y_id=p1.id, type_code_x_to_y="sibling"),
            db,
        )

        # Create Tree 1 (Root + Sub-group)
        res_root = client.post("/groups", json={"name": "শিকদার বংশ"}, headers=headers)
        root_id = res_root.json()["id"]

        res_sub = client.post(
            "/groups", json={"name": "শিকদার উত্তর শাখা", "parent_group_id": root_id}, headers=headers
        )
        sub_id = res_sub.json()["id"]

        # Add p1 to root
        res_add_root = client.post(
            f"/groups/{root_id}/members",
            json={"person_id": str(p1.id)},
            headers=headers,
        )
        assert res_add_root.status_code == 201

        # 1. Attempt adding p1 to the same root group again -> 409
        res_dup_root = client.post(
            f"/groups/{root_id}/members",
            json={"person_id": str(p1.id)},
            headers=headers,
        )
        assert res_dup_root.status_code == 409
        assert res_dup_root.json()["error"]["code"] == "already_member_in_tree"

        # 2. Attempt adding p1 to sub-group in same tree -> 409
        res_dup_sub = client.post(
            f"/groups/{sub_id}/members",
            json={"person_id": str(p1.id)},
            headers=headers,
        )
        assert res_dup_sub.status_code == 409
        assert res_dup_sub.json()["error"]["code"] == "already_member_in_tree"

        # 3. Adding p1 to a completely different group tree IS allowed
        res_other_tree = client.post("/groups", json={"name": "অন্য বংশ"}, headers=headers)
        other_root_id = res_other_tree.json()["id"]

        res_add_other = client.post(
            f"/groups/{other_root_id}/members",
            json={"person_id": str(p1.id)},
            headers=headers,
        )
        assert res_add_other.status_code == 201
    finally:
        db.close()


# ---------------------------------------------------------------------------
# 3. Atomic member move without duplicate conflict
# ---------------------------------------------------------------------------


def test_atomic_member_move_between_subgroups(auth_headers):
    """Moving member between sub-groups in same tree succeeds without unique index conflict."""
    headers, _, ego_id = auth_headers
    db = SessionLocal()
    try:
        p1 = create_test_person("মুভ সদস্য", db)
        create_relationship(
            RelationshipCreate(person_x_id=ego_id, person_y_id=p1.id, type_code_x_to_y="child"),
            db,
        )

        res_root = client.post("/groups", json={"name": "প্রধান পরিবার"}, headers=headers)
        root_id = res_root.json()["id"]

        res_sub_a = client.post(
            "/groups", json={"name": "শাখা ক", "parent_group_id": root_id}, headers=headers
        )
        sub_a_id = res_sub_a.json()["id"]

        res_sub_b = client.post(
            "/groups", json={"name": "শাখা খ", "parent_group_id": root_id}, headers=headers
        )
        sub_b_id = res_sub_b.json()["id"]

        # Add p1 to sub_a
        res_add = client.post(
            f"/groups/{sub_a_id}/members",
            json={"person_id": str(p1.id), "role_label": "শাখা ক সদস্য"},
            headers=headers,
        )
        assert res_add.status_code == 201

        # Direct members check: sub_a has 1, sub_b has 0
        assert len(client.get(f"/groups/{sub_a_id}/members", headers=headers).json()) == 1
        assert len(client.get(f"/groups/{sub_b_id}/members", headers=headers).json()) == 0

        # Move p1 from sub_a to sub_b
        res_move = client.post(
            f"/groups/{sub_a_id}/members/{p1.id}/move",
            json={"to_group_id": sub_b_id, "role_label": "শাখা খ স্থানান্তরিত"},
            headers=headers,
        )
        assert res_move.status_code == 200
        move_data = res_move.json()
        assert move_data["group_id"] == sub_b_id
        assert move_data["role_label"] == "শাখা খ স্থানান্তরিত"

        # Verify old membership soft-deleted and new membership active
        members_a = client.get(f"/groups/{sub_a_id}/members", headers=headers).json()
        assert len(members_a) == 0

        members_b = client.get(f"/groups/{sub_b_id}/members", headers=headers).json()
        assert len(members_b) == 1
        assert members_b[0]["person_id"] == str(p1.id)

        # Move p1 from sub_b up to root
        res_move_root = client.post(
            f"/groups/{sub_b_id}/members/{p1.id}/move",
            json={"to_group_id": root_id, "role_label": "মূল সদস্য"},
            headers=headers,
        )
        assert res_move_root.status_code == 200
        assert res_move_root.json()["group_id"] == root_id

        assert len(client.get(f"/groups/{sub_b_id}/members", headers=headers).json()) == 0
        assert len(client.get(f"/groups/{root_id}/members", headers=headers).json()) == 1
    finally:
        db.close()


# ---------------------------------------------------------------------------
# 4. Effective members calculation after moves
# ---------------------------------------------------------------------------


def test_effective_members_calculation(auth_headers):
    """Effective members of group G = direct members of G ∪ direct members of all G's descendants."""
    headers, _, ego_id = auth_headers
    db = SessionLocal()
    try:
        p_root = create_test_person("মূল কর্তা", db)
        p_child = create_test_person("শাখা প্রধান", db)
        p_grand = create_test_person("উপ-শাখা সদস্য", db)

        # Wire family relationships to seed and add
        create_relationship(
            RelationshipCreate(
                person_x_id=ego_id, person_y_id=p_root.id, type_code_x_to_y="parent"
            ),
            db,
        )
        create_relationship(
            RelationshipCreate(
                person_x_id=p_root.id, person_y_id=p_child.id, type_code_x_to_y="child"
            ),
            db,
        )
        create_relationship(
            RelationshipCreate(
                person_x_id=p_child.id, person_y_id=p_grand.id, type_code_x_to_y="child"
            ),
            db,
        )

        # Build 3-level hierarchy
        res_r = client.post("/groups", json={"name": "লেভেল ১ মূল"}, headers=headers)
        r_id = res_r.json()["id"]

        res_c = client.post(
            "/groups", json={"name": "লেভেল ২ শাখা", "parent_group_id": r_id}, headers=headers
        )
        c_id = res_c.json()["id"]

        res_g = client.post(
            "/groups", json={"name": "লেভেল ৩ উপ-শাখা", "parent_group_id": c_id}, headers=headers
        )
        g_id = res_g.json()["id"]

        # Add 1 member to each level
        client.post(f"/groups/{r_id}/members", json={"person_id": str(p_root.id)}, headers=headers)
        client.post(f"/groups/{c_id}/members", json={"person_id": str(p_child.id)}, headers=headers)
        client.post(f"/groups/{g_id}/members", json={"person_id": str(p_grand.id)}, headers=headers)

        # --- Direct members check (effective=false) ---
        assert len(client.get(f"/groups/{r_id}/members", headers=headers).json()) == 1
        assert len(client.get(f"/groups/{c_id}/members", headers=headers).json()) == 1
        assert len(client.get(f"/groups/{g_id}/members", headers=headers).json()) == 1

        # --- Effective members check (effective=true) ---
        # Level 3 (leaf): effective = [p_grand] (count: 1)
        eff_g = client.get(f"/groups/{g_id}/members?effective=true", headers=headers).json()
        assert len(eff_g) == 1
        assert eff_g[0]["person_id"] == str(p_grand.id)

        # Level 2 (intermediate): effective = [p_child, p_grand] (count: 2)
        eff_c = client.get(f"/groups/{c_id}/members?effective=true", headers=headers).json()
        assert len(eff_c) == 2
        eff_c_pids = {m["person_id"] for m in eff_c}
        assert str(p_child.id) in eff_c_pids
        assert str(p_grand.id) in eff_c_pids

        # Level 1 (root): effective = [p_root, p_child, p_grand] (count: 3)
        eff_r = client.get(f"/groups/{r_id}/members?effective=true", headers=headers).json()
        assert len(eff_r) == 3
        eff_r_pids = {m["person_id"] for m in eff_r}
        assert str(p_root.id) in eff_r_pids
        assert str(p_child.id) in eff_r_pids
        assert str(p_grand.id) in eff_r_pids

        # Check effective_member_count on group response
        group_r_resp = client.get(f"/groups/{r_id}", headers=headers).json()
        assert group_r_resp["member_count"] == 1
        assert group_r_resp["effective_member_count"] == 3

        # Move p_grand from level 3 up to level 2
        client.post(
            f"/groups/{g_id}/members/{p_grand.id}/move",
            json={"to_group_id": c_id},
            headers=headers,
        )

        # Now level 3 has 0 effective members
        assert (
            len(client.get(f"/groups/{g_id}/members?effective=true", headers=headers).json()) == 0
        )
        # Level 2 now has 2 direct and 2 effective members
        assert len(client.get(f"/groups/{c_id}/members", headers=headers).json()) == 2
        assert (
            len(client.get(f"/groups/{c_id}/members?effective=true", headers=headers).json()) == 2
        )
        # Root still has 3 effective members
        assert (
            len(client.get(f"/groups/{r_id}/members?effective=true", headers=headers).json()) == 3
        )
    finally:
        db.close()


# ---------------------------------------------------------------------------
# 5. Max depth limit & 6. Sub-group kind constraint
# ---------------------------------------------------------------------------


def test_depth_limit_and_subgroup_kind_constraints(auth_headers):
    """Sub-groups max depth 3 and restricted to kind='family' (§5.2)."""
    headers, _, _ = auth_headers
    db = SessionLocal()
    try:
        # Depth 1
        res1 = client.post("/groups", json={"name": "মূল পরিবার", "kind": "family"}, headers=headers)
        assert res1.status_code == 201
        d1_id = res1.json()["id"]
        assert res1.json()["depth"] == 1

        # Depth 2
        res2 = client.post(
            "/groups", json={"name": "শাখা পরিবার", "parent_group_id": d1_id}, headers=headers
        )
        assert res2.status_code == 201
        d2_id = res2.json()["id"]
        assert res2.json()["depth"] == 2

        # Depth 3
        res3 = client.post(
            "/groups", json={"name": "উপ-শাখা পরিবার", "parent_group_id": d2_id}, headers=headers
        )
        assert res3.status_code == 201
        d3_id = res3.json()["id"]
        assert res3.json()["depth"] == 3

        # Depth 4 -> rejected with 422
        res4 = client.post(
            "/groups",
            json={"name": "অতিরিক্ত গভীর পরিবার", "parent_group_id": d3_id},
            headers=headers,
        )
        assert res4.status_code == 422
        assert res4.json()["error"]["code"] == "max_depth_exceeded"

        # Sub-group under political_circle -> rejected with 422
        res_pol = client.post(
            "/groups", json={"name": "রাজনৈতিক বৃত্ত", "kind": "political_circle"}, headers=headers
        )
        pol_id = res_pol.json()["id"]

        res_sub_pol = client.post(
            "/groups", json={"name": "উপ-রাজনৈতিক দল", "parent_group_id": pol_id}, headers=headers
        )
        assert res_sub_pol.status_code == 422
        assert res_sub_pol.json()["error"]["code"] == "subgroups_not_allowed"

        # Sub-group under friend_gang -> rejected with 422
        res_gang = client.post(
            "/groups", json={"name": "বন্ধু আড্ডা", "kind": "friend_gang"}, headers=headers
        )
        gang_id = res_gang.json()["id"]

        res_sub_gang = client.post(
            "/groups", json={"name": "উপ-আড্ডা", "parent_group_id": gang_id}, headers=headers
        )
        assert res_sub_gang.status_code == 422
        assert res_sub_gang.json()["error"]["code"] == "subgroups_not_allowed"
    finally:
        db.close()


# ---------------------------------------------------------------------------
# 7. Group tree endpoint & 8. Person groups listing
# ---------------------------------------------------------------------------


def test_group_tree_and_person_groups(auth_headers):
    """GET /groups/{id}/tree and GET /persons/{id}/groups (§5.2, §18)."""
    headers, _, ego_id = auth_headers
    db = SessionLocal()
    try:
        p1 = create_test_person("সদস্য ক", db)
        create_relationship(
            RelationshipCreate(person_x_id=ego_id, person_y_id=p1.id, type_code_x_to_y="sibling"),
            db,
        )

        # Hierarchy: Root -> ChildA, ChildB; ChildA -> GrandchildA
        res_r = client.post("/groups", json={"name": "বৃক্ষ মূল"}, headers=headers)
        r_id = res_r.json()["id"]

        res_ca = client.post(
            "/groups", json={"name": "শাখা ক", "parent_group_id": r_id}, headers=headers
        )
        ca_id = res_ca.json()["id"]

        res_cb = client.post(
            "/groups", json={"name": "শাখা খ", "parent_group_id": r_id}, headers=headers
        )
        cb_id = res_cb.json()["id"]

        res_gca = client.post(
            "/groups", json={"name": "উপ-শাখা ক১", "parent_group_id": ca_id}, headers=headers
        )
        gca_id = res_gca.json()["id"]

        # Tree response check
        res_tree = client.get(f"/groups/{r_id}/tree", headers=headers)
        assert res_tree.status_code == 200
        tree = res_tree.json()
        assert tree["id"] == r_id
        assert len(tree["children"]) == 2
        child_ids = [c["id"] for c in tree["children"]]
        assert ca_id in child_ids
        assert cb_id in child_ids

        ca_node = next(c for c in tree["children"] if c["id"] == ca_id)
        assert len(ca_node["children"]) == 1
        assert ca_node["children"][0]["id"] == gca_id

        # Add p1 to group ChildA
        client.post(
            f"/groups/{ca_id}/members",
            json={"person_id": str(p1.id), "role_label": "নেতা"},
            headers=headers,
        )

        # Also add p1 to a political circle
        res_pol = client.post(
            "/groups", json={"name": "নাগরিক ফোরাম", "kind": "political_circle"}, headers=headers
        )
        pol_id = res_pol.json()["id"]
        client.post(f"/groups/{pol_id}/members", json={"person_id": str(p1.id)}, headers=headers)

        # Verify GET /persons/{p1.id}/groups returns both groups
        res_pg = client.get(f"/persons/{p1.id}/groups", headers=headers)
        assert res_pg.status_code == 200
        p_groups = res_pg.json()
        assert len(p_groups) == 2
        pg_ids = {g["id"] for g in p_groups}
        assert ca_id in pg_ids
        assert pol_id in pg_ids

        # Remove p1 from political circle
        res_rem = client.delete(f"/groups/{pol_id}/members/{p1.id}", headers=headers)
        assert res_rem.status_code == 204

        # Now only ca_id returned
        res_pg2 = client.get(f"/persons/{p1.id}/groups", headers=headers)
        assert len(res_pg2.json()) == 1
        assert res_pg2.json()[0]["id"] == ca_id
    finally:
        db.close()


# ---------------------------------------------------------------------------
# 9. Cascade soft-delete: group delete & person delete cascades
# ---------------------------------------------------------------------------


def test_cascade_soft_delete_group_and_person(auth_headers):
    """Soft deleting a group cascades to descendants/members; soft deleting person cascades to memberships."""
    headers, _, ego_id = auth_headers
    db = SessionLocal()
    try:
        p1 = create_test_person("ক্যাসকেড ব্যক্তি", db)
        create_relationship(
            RelationshipCreate(person_x_id=ego_id, person_y_id=p1.id, type_code_x_to_y="sibling"),
            db,
        )

        # 1. Group hierarchy cascade delete
        res_root = client.post("/groups", json={"name": "ক্যাসকেড মূল"}, headers=headers)
        root_id = res_root.json()["id"]

        res_sub = client.post(
            "/groups", json={"name": "ক্যাসকেড শাখা", "parent_group_id": root_id}, headers=headers
        )
        sub_id = res_sub.json()["id"]

        client.post(f"/groups/{sub_id}/members", json={"person_id": str(p1.id)}, headers=headers)

        # Delete root group
        res_del_g = client.delete(f"/groups/{root_id}", headers=headers)
        assert res_del_g.status_code == 204

        # Sub-group and root are both 404
        assert client.get(f"/groups/{root_id}", headers=headers).status_code == 404
        assert client.get(f"/groups/{sub_id}", headers=headers).status_code == 404

        # Memberships in that tree are no longer listed in /persons/{id}/groups
        assert len(client.get(f"/persons/{p1.id}/groups", headers=headers).json()) == 0

        # 2. Person soft-delete cascades to group memberships
        res_active_g = client.post(
            "/groups", json={"name": "সক্রিয় দল", "kind": "political_circle"}, headers=headers
        )
        active_gid = res_active_g.json()["id"]
        client.post(
            f"/groups/{active_gid}/members", json={"person_id": str(p1.id)}, headers=headers
        )

        assert len(client.get(f"/groups/{active_gid}/members", headers=headers).json()) == 1

        # Soft delete person p1
        res_del_p = client.delete(f"/persons/{p1.id}", headers=headers)
        assert res_del_p.status_code == 204

        # In DB: GroupMember row for p1 should be soft-deleted by cascade
        gm = (
            db.query(GroupMember)
            .filter(GroupMember.group_id == active_gid, GroupMember.person_id == p1.id)
            .first()
        )
        assert gm.deleted_at is not None, "GroupMember should be cascaded on person soft-delete"

        # Not returned in active members
        assert len(client.get(f"/groups/{active_gid}/members", headers=headers).json()) == 0

        # Restore person p1
        res_res_p = client.post(f"/persons/{p1.id}/restore", headers=headers)
        assert res_res_p.status_code == 200

        # In DB: GroupMember row for p1 restored
        db.expire_all()
        gm_after = (
            db.query(GroupMember)
            .filter(GroupMember.group_id == active_gid, GroupMember.person_id == p1.id)
            .first()
        )
        assert gm_after.deleted_at is None, "GroupMember should be un-cascaded on person restore"

        # Active members returns p1 again
        assert len(client.get(f"/groups/{active_gid}/members", headers=headers).json()) == 1
    finally:
        db.close()

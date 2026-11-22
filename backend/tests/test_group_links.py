import pytest
from fastapi.testclient import TestClient

from app.core.db import SessionLocal
from app.core.deps import limiter
from app.core.security import create_access_token
from app.main import app
from app.models.group import FamilyGroup, GroupLink, GroupMember
from app.models.user import User
from app.utils.uuid7 import uuid7

client = TestClient(app)


@pytest.fixture(autouse=True)
def clean_db():
    limiter.enabled = False
    db = SessionLocal()
    try:
        db.query(GroupLink).delete()
        db.query(GroupMember).delete()
        db.query(FamilyGroup).delete()
        db.query(User).delete()
        db.commit()
    finally:
        db.close()
    yield
    limiter.enabled = True
    db = SessionLocal()
    try:
        db.query(GroupLink).delete()
        db.query(GroupMember).delete()
        db.query(FamilyGroup).delete()
        db.query(User).delete()
        db.commit()
    finally:
        db.close()


@pytest.fixture
def auth_headers():
    db = SessionLocal()
    try:
        user = User(username="test_owner", password_hash="hashed_pw")
        db.add(user)
        db.commit()
        token = create_access_token(user_id=user.id, username=user.username)
        return {"Authorization": f"Bearer {token}"}
    finally:
        db.close()


@pytest.fixture
def two_groups():
    db = SessionLocal()
    try:
        g1_id = uuid7()
        g2_id = uuid7()
        g1 = FamilyGroup(
            id=g1_id,
            name="মিয়া পরিবার",
            kind="family",
            root_group_id=g1_id,
            search_text="মিয়া পরিবার",
        )
        g2 = FamilyGroup(
            id=g2_id,
            name="চৌধুরী পরিবার",
            kind="family",
            root_group_id=g2_id,
            search_text="চৌধুরী পরিবার",
        )
        db.add_all([g1, g2])
        db.commit()
        return g1_id, g2_id
    finally:
        db.close()


def test_create_group_link_success_and_bilingual_labels(auth_headers, two_groups):
    g1_id, g2_id = two_groups

    # 1. Create in_laws link
    payload = {
        "from_group_id": str(g1_id),
        "to_group_id": str(g2_id),
        "link_type": "in_laws",
        "note": "মিয়া পরিবারের বড় ছেলে চৌধুরী পরিবারে বিয়ে করেছে",
    }
    resp = client.post("/api/v1/group-links", json=payload, headers=auth_headers)
    assert resp.status_code == 201, resp.text
    data = resp.json()
    assert data["from_group_id"] == str(g1_id)
    assert data["to_group_id"] == str(g2_id)
    assert data["link_type"] == "in_laws"
    assert data["label_bn"] == "শ্বশুরবাড়ি"
    assert data["label_en"] == "In-laws"
    assert data["note"] == payload["note"]
    assert data["from_group_name"] == "মিয়া পরিবার"
    assert data["to_group_name"] == "চৌধুরী পরিবার"


def test_group_link_validations(auth_headers, two_groups):
    g1_id, g2_id = two_groups

    # 1. Self-link rejection (from == to)
    self_link = {
        "from_group_id": str(g1_id),
        "to_group_id": str(g1_id),
        "link_type": "in_laws",
    }
    res_self = client.post("/api/v1/group-links", json=self_link, headers=auth_headers)
    assert res_self.status_code == 422

    # 2. Non-existent group
    bad_id = str(uuid7())
    bad_group = {
        "from_group_id": str(g1_id),
        "to_group_id": bad_id,
        "link_type": "maternal",
    }
    res_bad = client.post("/api/v1/group-links", json=bad_group, headers=auth_headers)
    assert res_bad.status_code == 404

    # 3. Create valid link
    valid_link = {
        "from_group_id": str(g1_id),
        "to_group_id": str(g2_id),
        "link_type": "maternal",
    }
    res_ok = client.post("/api/v1/group-links", json=valid_link, headers=auth_headers)
    assert res_ok.status_code == 201

    # 4. Duplicate active link rejection (409 Conflict)
    res_dup = client.post("/api/v1/group-links", json=valid_link, headers=auth_headers)
    assert res_dup.status_code == 409


def test_group_links_crud_and_filters(auth_headers, two_groups):
    g1_id, g2_id = two_groups

    # Create link
    payload = {
        "from_group_id": str(g1_id),
        "to_group_id": str(g2_id),
        "link_type": "paternal_branch",
        "note": "মূল বংশের শাখা",
    }
    res = client.post("/api/v1/group-links", json=payload, headers=auth_headers)
    assert res.status_code == 201
    link_id = res.json()["id"]

    # 1. Get by ID
    get_res = client.get(f"/api/v1/group-links/{link_id}", headers=auth_headers)
    assert get_res.status_code == 200
    assert get_res.json()["label_bn"] == "বংশের শাখা"
    assert get_res.json()["label_en"] == "Paternal Branch"

    # 2. List with filter by group_id
    list_res = client.get(f"/api/v1/group-links?group_id={g1_id}", headers=auth_headers)
    assert list_res.status_code == 200
    assert len(list_res.json()) == 1

    # 3. Patch link
    patch_res = client.patch(
        f"/api/v1/group-links/{link_id}",
        json={"link_type": "branch", "note": "আপডেটেড নোট"},
        headers=auth_headers,
    )
    assert patch_res.status_code == 200
    p_data = patch_res.json()
    assert p_data["link_type"] == "branch"
    assert p_data["label_bn"] == "শাখা"
    assert p_data["label_en"] == "Branch"
    assert p_data["note"] == "আপডেটেড নোট"

    # 4. Delete link (soft delete)
    del_res = client.delete(f"/api/v1/group-links/{link_id}", headers=auth_headers)
    assert del_res.status_code == 204

    # 5. Get after delete -> 404
    assert client.get(f"/api/v1/group-links/{link_id}", headers=auth_headers).status_code == 404

    # 6. Re-creation allowed after deletion
    res_re = client.post("/api/v1/group-links", json=payload, headers=auth_headers)
    assert res_re.status_code == 201

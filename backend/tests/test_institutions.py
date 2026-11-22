import pytest
from fastapi.testclient import TestClient

from app.core.db import SessionLocal
from app.core.deps import limiter
from app.core.security import create_access_token
from app.main import app
from app.models.institution import Institution, PersonInstitution
from app.models.location import Location
from app.models.person import Person
from app.models.user import User

client = TestClient(app)


@pytest.fixture(autouse=True)
def clean_db():
    limiter.enabled = False
    db = SessionLocal()
    try:
        db.query(PersonInstitution).delete()
        db.query(Institution).delete()
        db.query(Person).delete()
        db.query(User).delete()
        db.commit()
    finally:
        db.close()
    yield
    limiter.enabled = True
    db = SessionLocal()
    try:
        db.query(PersonInstitution).delete()
        db.query(Institution).delete()
        db.query(Person).delete()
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
def sample_location_ids():
    """Fetch Dhaka division, Dhaka district, Mirpur upazila from seeded DB."""
    db = SessionLocal()
    try:
        upz = (
            db.query(Location)
            .filter(Location.name_en == "Mirpur", Location.level == "upazila")
            .first()
        )
        assert upz is not None, "Seeded Mirpur upazila should exist"
        dist = db.query(Location).filter(Location.id == upz.parent_id).first()
        div = db.query(Location).filter(Location.id == dist.parent_id).first()
        ctg_dist = (
            db.query(Location)
            .filter(Location.name_en == "Chattogram", Location.level == "district")
            .first()
        )
        return {
            "division_id": div.id,
            "district_id": dist.id,
            "upazila_id": upz.id,
            "division_name": div.name_bn,
            "district_name": dist.name_bn,
            "upazila_name": upz.name_bn,
            "inconsistent_district_id": ctg_dist.id if ctg_dist else 999999,
        }
    finally:
        db.close()


def test_institution_create_and_location_autofill(auth_headers, sample_location_ids):
    # 1. Test creation with just upazila_id -> auto-fills district and division
    payload = {
        "name": "ধানমন্ডি সরকারি উচ্চ বিদ্যালয়",
        "name_en": "Dhanmondi Government High School",
        "type": "school",
        "phone": "01711223344",
        "upazila_id": sample_location_ids["upazila_id"],
        "para_village": "Road 8/A",
        "note": "Oldest school in Dhanmondi",
    }
    resp = client.post("/api/v1/institutions", json=payload, headers=auth_headers)
    assert resp.status_code == 201, resp.text
    data = resp.json()
    assert data["name"] == payload["name"]
    assert data["type"] == "school"
    assert data["phone"] == "+8801711223344"
    assert data["upazila_id"] == sample_location_ids["upazila_id"]
    assert data["district_id"] == sample_location_ids["district_id"]
    assert data["division_id"] == sample_location_ids["division_id"]
    assert data["division_name"] == sample_location_ids["division_name"]
    assert data["district_name"] == sample_location_ids["district_name"]
    assert data["upazila_name"] == sample_location_ids["upazila_name"]

    # 2. Inconsistent location check -> 422
    inconsistent_payload = {
        "name": "Invalid Location Office",
        "type": "govt_office",
        "upazila_id": sample_location_ids["upazila_id"],
        "district_id": sample_location_ids["inconsistent_district_id"],
    }
    bad_resp = client.post("/api/v1/institutions", json=inconsistent_payload, headers=auth_headers)
    assert bad_resp.status_code == 422

    # 3. Invalid institution type -> 422
    bad_type_payload = {
        "name": "Invalid Type Org",
        "type": "unknown_type",
    }
    bad_type_resp = client.post("/api/v1/institutions", json=bad_type_payload, headers=auth_headers)
    assert bad_type_resp.status_code == 422


def test_institution_list_cursor_and_filters(auth_headers, sample_location_ids):
    # Create multiple institutions
    types = ["bank", "hospital", "ngo", "business"]
    inst_ids = []
    for i, t in enumerate(types):
        res = client.post(
            "/api/v1/institutions",
            json={
                "name": f"প্রতিষ্ঠান {i}",
                "name_en": f"Institution {i}",
                "type": t,
                "phone": f"0171000000{i}",
                "upazila_id": sample_location_ids["upazila_id"],
                "para_village": f"Sector {i}",
            },
            headers=auth_headers,
        )
        assert res.status_code == 201
        inst_ids.append(res.json()["id"])

    # 1. Filter by type
    bank_resp = client.get("/api/v1/institutions?type=bank", headers=auth_headers)
    assert bank_resp.status_code == 200
    assert len(bank_resp.json()["items"]) == 1
    assert bank_resp.json()["items"][0]["type"] == "bank"

    # 2. Filter by search q (Bengali & English)
    q_bn_resp = client.get("/api/v1/institutions?q=প্রতিষ্ঠান 2", headers=auth_headers)
    assert q_bn_resp.status_code == 200
    assert len(q_bn_resp.json()["items"]) == 1
    assert q_bn_resp.json()["items"][0]["name"] == "প্রতিষ্ঠান 2"

    q_en_resp = client.get("/api/v1/institutions?q=Institution 3", headers=auth_headers)
    assert q_en_resp.status_code == 200
    assert len(q_en_resp.json()["items"]) == 1
    assert q_en_resp.json()["items"][0]["name_en"] == "Institution 3"

    # Search by phone
    q_phone_resp = client.get("/api/v1/institutions?q=01710000001", headers=auth_headers)
    assert q_phone_resp.status_code == 200
    assert len(q_phone_resp.json()["items"]) == 1
    assert q_phone_resp.json()["items"][0]["phone"] == "+8801710000001"

    # 3. Cursor pagination
    page1 = client.get("/api/v1/institutions?limit=2", headers=auth_headers)
    assert page1.status_code == 200
    p1_data = page1.json()
    assert len(p1_data["items"]) == 2
    assert p1_data["next_cursor"] is not None

    page2 = client.get(
        f"/api/v1/institutions?limit=2&cursor={p1_data['next_cursor']}", headers=auth_headers
    )
    assert page2.status_code == 200
    p2_data = page2.json()
    assert len(p2_data["items"]) == 2

    # Verify no overlaps between page1 and page2
    p1_ids = {item["id"] for item in p1_data["items"]}
    p2_ids = {item["id"] for item in p2_data["items"]}
    assert p1_ids.isdisjoint(p2_ids)


def test_institution_update_and_delete_restore(auth_headers, sample_location_ids):
    # 1. Create
    res = client.post(
        "/api/v1/institutions",
        json={
            "name": "জনতা ব্যাংক ধানমন্ডি শাখা",
            "type": "bank",
            "upazila_id": sample_location_ids["upazila_id"],
        },
        headers=auth_headers,
    )
    assert res.status_code == 201
    inst_id = res.json()["id"]

    # 2. Patch
    patch_res = client.patch(
        f"/api/v1/institutions/{inst_id}",
        json={"name": "জনতা ব্যাংক লিমিটেড", "phone": "01811223344", "note": "Updated note"},
        headers=auth_headers,
    )
    assert patch_res.status_code == 200
    p_data = patch_res.json()
    assert p_data["name"] == "জনতা ব্যাংক লিমিটেড"
    assert p_data["phone"] == "+8801811223344"
    assert p_data["note"] == "Updated note"

    # 3. Soft delete
    del_res = client.delete(f"/api/v1/institutions/{inst_id}", headers=auth_headers)
    assert del_res.status_code == 204

    # 4. Verify 404 after deletion
    get_res = client.get(f"/api/v1/institutions/{inst_id}", headers=auth_headers)
    assert get_res.status_code == 404

    # 5. Restore
    restore_res = client.post(f"/api/v1/institutions/{inst_id}/restore", headers=auth_headers)
    assert restore_res.status_code == 200
    assert restore_res.json()["name"] == "জনতা ব্যাংক লিমিটেড"


def test_person_institution_crud_and_validation(auth_headers, sample_location_ids):
    # 1. Create a Person
    p_res = client.post(
        "/api/v1/persons",
        json={"full_name": "রাকিবুল ইসলাম", "occupation": "ব্যাংকার"},
        headers=auth_headers,
    )
    assert p_res.status_code == 201
    person_id = p_res.json()["id"]

    # 2. Create an Institution
    i_res = client.post(
        "/api/v1/institutions",
        json={"name": "ব্র্যাক ব্যাংক", "type": "bank"},
        headers=auth_headers,
    )
    assert i_res.status_code == 201
    institution_id = i_res.json()["id"]

    # 3. Validation: is_current=True with left_year -> 422
    bad_current = client.post(
        "/api/v1/person-institutions",
        json={
            "person_id": person_id,
            "institution_id": institution_id,
            "designation": "Manager",
            "is_current": True,
            "joined_year": 2020,
            "left_year": 2023,
        },
        headers=auth_headers,
    )
    assert bad_current.status_code == 422

    # 4. Validation: left_year < joined_year -> 422
    bad_years = client.post(
        "/api/v1/person-institutions",
        json={
            "person_id": person_id,
            "institution_id": institution_id,
            "designation": "Manager",
            "is_current": False,
            "joined_year": 2023,
            "left_year": 2020,
        },
        headers=auth_headers,
    )
    assert bad_years.status_code == 422

    # 5. Successful creation: current affiliation
    aff_res = client.post(
        "/api/v1/person-institutions",
        json={
            "person_id": person_id,
            "institution_id": institution_id,
            "designation": "Branch Manager",
            "is_current": True,
            "joined_year": 2021,
            "note": "Promoted in 2023",
        },
        headers=auth_headers,
    )
    assert aff_res.status_code == 201
    aff_data = aff_res.json()
    aff_id = aff_data["id"]
    assert aff_data["designation"] == "Branch Manager"
    assert aff_data["is_current"] is True
    assert aff_data["left_year"] is None
    assert aff_data["person_name"] == "রাকিবুল ইসলাম"
    assert aff_data["institution_name"] == "ব্র্যাক ব্যাংক"

    # 6. Duplicate active affiliation -> 409 Conflict
    dup_res = client.post(
        "/api/v1/person-institutions",
        json={
            "person_id": person_id,
            "institution_id": institution_id,
            "designation": "Branch Manager",
            "joined_year": 2021,
        },
        headers=auth_headers,
    )
    assert dup_res.status_code == 409

    # 7. Update: mark as former (is_current=False) and supply left_year
    patch_aff = client.patch(
        f"/api/v1/person-institutions/{aff_id}",
        json={"is_current": False, "left_year": 2024},
        headers=auth_headers,
    )
    assert patch_aff.status_code == 200
    p_aff_data = patch_aff.json()
    assert p_aff_data["is_current"] is False
    assert p_aff_data["left_year"] == 2024

    # 8. Update: mark back as current -> auto-clears left_year
    patch_back = client.patch(
        f"/api/v1/person-institutions/{aff_id}",
        json={"is_current": True},
        headers=auth_headers,
    )
    assert patch_back.status_code == 200
    assert patch_back.json()["is_current"] is True
    assert patch_back.json()["left_year"] is None

    # 9. Delete affiliation
    del_aff = client.delete(f"/api/v1/person-institutions/{aff_id}", headers=auth_headers)
    assert del_aff.status_code == 204

    # Verify deleted
    get_deleted = client.get(f"/api/v1/person-institutions/{aff_id}", headers=auth_headers)
    assert get_deleted.status_code == 404


def test_institution_people_endpoint(auth_headers):
    # Create Institution
    inst_res = client.post(
        "/api/v1/institutions",
        json={"name": "ঢাকা মেডিকেল কলেজ হাসপাতাল", "type": "hospital"},
        headers=auth_headers,
    )
    inst_id = inst_res.json()["id"]

    # Create 3 persons:
    # Person 1: Current Doctor, joined 2022
    p1 = client.post(
        "/api/v1/persons", json={"full_name": "ডাঃ নাফিস আহমেদ"}, headers=auth_headers
    ).json()["id"]
    client.post(
        "/api/v1/person-institutions",
        json={
            "person_id": p1,
            "institution_id": inst_id,
            "designation": "Assistant Professor",
            "is_current": True,
            "joined_year": 2022,
        },
        headers=auth_headers,
    )

    # Person 2: Current Doctor, joined 2018
    p2 = client.post(
        "/api/v1/persons", json={"full_name": "ডাঃ সামিরা হক"}, headers=auth_headers
    ).json()["id"]
    client.post(
        "/api/v1/person-institutions",
        json={
            "person_id": p2,
            "institution_id": inst_id,
            "designation": "Associate Professor",
            "is_current": True,
            "joined_year": 2018,
        },
        headers=auth_headers,
    )

    # Person 3: Former Doctor, joined 2015, left 2021
    p3 = client.post(
        "/api/v1/persons", json={"full_name": "ডাঃ তানভীর হাসান"}, headers=auth_headers
    ).json()["id"]
    client.post(
        "/api/v1/person-institutions",
        json={
            "person_id": p3,
            "institution_id": inst_id,
            "designation": "Medical Officer",
            "is_current": False,
            "joined_year": 2015,
            "left_year": 2021,
        },
        headers=auth_headers,
    )

    # Query GET /institutions/{id}/people
    people_res = client.get(f"/api/v1/institutions/{inst_id}/people", headers=auth_headers)
    assert people_res.status_code == 200
    res_data = people_res.json()
    assert res_data["institution_id"] == inst_id
    assert res_data["total"] == 3
    assert len(res_data["current"]) == 2
    assert len(res_data["former"]) == 1

    # Current should be ordered joined_year desc: p1 (2022), then p2 (2018)
    assert res_data["current"][0]["person_id"] == p1
    assert res_data["current"][0]["joined_year"] == 2022
    assert res_data["current"][1]["person_id"] == p2
    assert res_data["current"][1]["joined_year"] == 2018

    # Former should have p3
    assert res_data["former"][0]["person_id"] == p3
    assert res_data["former"][0]["left_year"] == 2021

    # Also test person's institutions endpoint
    p_insts_res = client.get(f"/api/v1/persons/{p1}/institutions", headers=auth_headers)
    assert p_insts_res.status_code == 200
    p_insts_data = p_insts_res.json()
    assert len(p_insts_data) == 1
    assert p_insts_data[0]["institution_name"] == "ঢাকা মেডিকেল কলেজ হাসপাতাল"


def test_cascade_delete_on_institution(auth_headers):
    # Create Institution & Person & PersonInstitution
    inst_id = client.post(
        "/api/v1/institutions",
        json={"name": "টেস্ট কোম্পানি", "type": "business"},
        headers=auth_headers,
    ).json()["id"]
    person_id = client.post(
        "/api/v1/persons",
        json={"full_name": "টেস্ট ইউজার"},
        headers=auth_headers,
    ).json()["id"]
    aff_id = client.post(
        "/api/v1/person-institutions",
        json={"person_id": person_id, "institution_id": inst_id, "designation": "Developer"},
        headers=auth_headers,
    ).json()["id"]

    # Delete institution
    del_inst = client.delete(f"/api/v1/institutions/{inst_id}", headers=auth_headers)
    assert del_inst.status_code == 204

    # Affiliation should now also be soft deleted
    aff_get = client.get(f"/api/v1/person-institutions/{aff_id}", headers=auth_headers)
    assert aff_get.status_code == 404

    # Restore institution
    res_inst = client.post(f"/api/v1/institutions/{inst_id}/restore", headers=auth_headers)
    assert res_inst.status_code == 200

    # Affiliation should now be restored
    aff_get_again = client.get(f"/api/v1/person-institutions/{aff_id}", headers=auth_headers)
    assert aff_get_again.status_code == 200

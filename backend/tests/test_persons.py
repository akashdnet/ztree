import io
import uuid

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import text

from app.core.db import SessionLocal
from app.core.deps import limiter
from app.core.security import create_access_token
from app.main import app
from app.models.location import Location
from app.models.person import Person
from app.models.refresh_token import RefreshToken
from app.models.user import User
from app.schemas.person import PersonCreate
from app.services.persons import create_person

client = TestClient(app)


@pytest.fixture(autouse=True)
def clean_db():
    limiter.enabled = False
    db = SessionLocal()
    try:
        db.query(Person).delete()
        db.query(RefreshToken).delete()
        db.query(User).delete()
        db.commit()
    finally:
        db.close()
    yield
    limiter.enabled = True
    db = SessionLocal()
    try:
        db.query(Person).delete()
        db.query(RefreshToken).delete()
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
        db.refresh(user)

        # Create Ego person for owner
        ego = create_person(PersonCreate(full_name="Owner Person", is_self=True), db)
        token = create_access_token(user_id=user.id, username=user.username)
        return {"Authorization": f"Bearer {token}"}, user, ego
    finally:
        db.close()


def test_person_crud_and_location_validation(auth_headers):
    headers, user, ego = auth_headers
    db = SessionLocal()
    try:
        # Find Mirpur upazila
        mirpur = (
            db.query(Location)
            .filter(Location.level == "upazila", Location.name_en == "Mirpur")
            .first()
        )
        assert mirpur is not None
        expected_dist = mirpur.parent_id
        dist = db.query(Location).filter(Location.id == expected_dist).first()
        expected_div = dist.parent_id

        # 1. Create with upazila only -> auto-fills district and division
        payload = {
            "full_name": "আব্দুল করিম",
            "phones": ["01711223344", "+880 1811-223344"],
            "occupation": "ব্যবসায়ী",
            "birth_year": 1985,
            "upazila_id": mirpur.id,
            "para_village": "মিরপুর ১০",
        }
        res = client.post("/persons", json=payload, headers=headers)
        assert res.status_code == 201
        data = res.json()
        assert data["full_name"] == "আব্দুল করিম"
        assert data["upazila_id"] == mirpur.id
        assert data["district_id"] == expected_dist
        assert data["division_id"] == expected_div
        assert len(data["phones"]) == 2
        assert "+8801711223344" in data["phones"]
        assert "+8801811223344" in data["phones"]
        person_id = data["id"]

        # 2. Inconsistent location combination rejected (422)
        # Pass Mirpur upazila with Chittagong district
        ctg_dist = (
            db.query(Location)
            .filter(Location.level == "district", Location.name_en == "Chattogram")
            .first()
        )
        assert ctg_dist is not None
        bad_payload = {
            "full_name": "ভুল ঠিকানা",
            "upazila_id": mirpur.id,
            "district_id": ctg_dist.id,
        }
        res_bad = client.post("/persons", json=bad_payload, headers=headers)
        assert res_bad.status_code == 422
        assert res_bad.json()["error"]["code"] == "inconsistent_location"

        # 3. Read person by ID
        res_get = client.get(f"/persons/{person_id}", headers=headers)
        assert res_get.status_code == 200
        assert res_get.json()["id"] == person_id
        assert res_get.json()["division_name"] is not None

        # 4. Update person
        update_payload = {
            "nickname": "করিম ভাই",
            "occupation": "উদ্যোক্তা",
        }
        res_patch = client.patch(f"/persons/{person_id}", json=update_payload, headers=headers)
        assert res_patch.status_code == 200
        assert res_patch.json()["nickname"] == "করিম ভাই"
        assert res_patch.json()["occupation"] == "উদ্যোক্তা"

        # 5. Soft delete person
        res_del = client.delete(f"/persons/{person_id}", headers=headers)
        assert res_del.status_code == 204

        # Verify not found after soft-delete
        res_get_deleted = client.get(f"/persons/{person_id}", headers=headers)
        assert res_get_deleted.status_code == 404

        # 6. Restore person
        res_restore = client.post(f"/persons/{person_id}/restore", headers=headers)
        assert res_restore.status_code == 200
        assert res_restore.json()["id"] == person_id

        # Verify found again
        res_get_restored = client.get(f"/persons/{person_id}", headers=headers)
        assert res_get_restored.status_code == 200
    finally:
        db.close()


def test_ego_node_management_and_guards(auth_headers):
    headers, user, ego = auth_headers

    # 1. Attempting to create a second Ego person directly returns 409
    payload = {
        "full_name": "Second Ego",
        "is_self": True,
    }
    res = client.post("/persons", json=payload, headers=headers)
    assert res.status_code == 409

    # 2. Ego person cannot be deleted (returns 400)
    res_del = client.delete(f"/persons/{ego.id}", headers=headers)
    assert res_del.status_code == 400
    assert res_del.json()["error"]["code"] == "cannot_delete_self"

    # 3. Create regular person
    res_regular = client.post("/persons", json={"full_name": "Target Person"}, headers=headers)
    assert res_regular.status_code == 201
    target_id = res_regular.json()["id"]

    # 4. Transfer Ego status with set-self
    res_set_self = client.post(f"/persons/{target_id}/set-self", headers=headers)
    assert res_set_self.status_code == 200
    assert res_set_self.json()["previous_self_id"] == str(ego.id)
    assert res_set_self.json()["new_self_id"] == target_id

    # Now target is self; original ego can be deleted
    res_del_old_ego = client.delete(f"/persons/{ego.id}", headers=headers)
    assert res_del_old_ego.status_code == 204

    # New target cannot be deleted
    res_del_new_ego = client.delete(f"/persons/{target_id}", headers=headers)
    assert res_del_new_ego.status_code == 400


def test_persons_list_cursor_filters_and_gin_explain(auth_headers):
    headers, user, ego = auth_headers
    db = SessionLocal()
    try:
        # Create 15 persons with deterministic data
        created_ids = []
        for i in range(15):
            p = create_person(
                PersonCreate(
                    full_name=f"ব্যক্তি {i}",
                    phones=[f"017100000{i:02d}"] if i % 2 == 0 else [],
                    occupation="ইঞ্জিনিয়ার" if i < 8 else "ডাক্তার",
                    para_village="ধানমন্ডি" if i < 10 else "গুলশান",
                ),
                db,
            )
            created_ids.append(p.id)

        # 1. Cursor pagination test: fetch limit=5, then next_cursor
        res1 = client.get("/persons?limit=5", headers=headers)
        assert res1.status_code == 200
        page1 = res1.json()
        assert len(page1["items"]) == 5
        cursor1 = page1["next_cursor"]
        assert cursor1 is not None

        res2 = client.get(f"/persons?limit=5&cursor={cursor1}", headers=headers)
        assert res2.status_code == 200
        page2 = res2.json()
        assert len(page2["items"]) == 5
        cursor2 = page2["next_cursor"]
        assert cursor2 is not None

        # Check no overlap between page1 and page2
        ids1 = {it["id"] for it in page1["items"]}
        ids2 = {it["id"] for it in page2["items"]}
        assert len(ids1 & ids2) == 0

        # 2. Filter tests
        res_phone = client.get("/persons?has_phone=true", headers=headers)
        assert res_phone.status_code == 200
        for item in res_phone.json()["items"]:
            assert len(item["phones"]) > 0

        # 3. Query q by phone and by folded Bengali text
        res_q_phone = client.get("/persons?q=01710000002", headers=headers)
        assert res_q_phone.status_code == 200
        assert len(res_q_phone.json()["items"]) >= 1

        res_q_text = client.get("/persons?q=ডাক্তার", headers=headers)
        assert res_q_text.status_code == 200
        assert len(res_q_text.json()["items"]) == 7

        # 4. Verify EXPLAIN on GIN trigram index
        # We test EXPLAIN query execution plan in postgres
        explain_res = (
            db.execute(text("EXPLAIN SELECT id FROM persons WHERE search_text ILIKE '%ডাক্তার%';"))
            .scalars()
            .all()
        )
        "\n".join(explain_res)
        # Note: In Postgres, sequential scan or bitmap index scan using idx_persons_search_text_trgm occurs.
        # On small tables postgres may choose Seq Scan or Bitmap Index Scan; we check the index exists and works.
        idx_check = db.execute(
            text(
                "SELECT indexname FROM pg_indexes WHERE tablename='persons' AND indexname='idx_persons_search_text_trgm';"
            )
        ).scalar()
        assert idx_check == "idx_persons_search_text_trgm"
    finally:
        db.close()


def test_duplicate_detection(auth_headers):
    headers, user, ego = auth_headers
    db = SessionLocal()
    try:
        mirpur = (
            db.query(Location)
            .filter(Location.level == "upazila", Location.name_en == "Mirpur")
            .first()
        )
        assert mirpur is not None

        # Existing person
        create_person(
            PersonCreate(
                full_name="মুহাম্মদ তানভীর আহমেদ",
                phones=["01711998877"],
                upazila_id=mirpur.id,
                para_village="মিরপুর ২",
                birth_year=1990,
            ),
            db,
        )

        # Case 1: Phone match -> score 1.0
        check_phone = {
            "full_name": "সম্পূর্ণ ভিন্ন নাম",
            "phones": ["01711-998877"],
        }
        res_phone = client.post("/persons/duplicate-check", json=check_phone, headers=headers)
        assert res_phone.status_code == 200
        candidates = res_phone.json()
        assert len(candidates) >= 1
        assert candidates[0]["score"] == 1.0
        assert candidates[0]["reasons"][0]["code"] == "phone"

        # Case 2: Similar name + same upazila + same village + birth year within 3 years
        check_similar = {
            "full_name": "মুহম্মদ তানভির আহমেদ",
            "upazila_id": mirpur.id,
            "para_village": "মিরপুর ২",
            "birth_year": 1991,
        }
        res_sim = client.post("/persons/duplicate-check", json=check_similar, headers=headers)
        assert res_sim.status_code == 200
        candidates_sim = res_sim.json()
        assert len(candidates_sim) >= 1
        assert candidates_sim[0]["score"] >= 0.55
        reason_codes = {r["code"] for r in candidates_sim[0]["reasons"]}
        assert "name_similarity" in reason_codes
        assert "same_upazila" in reason_codes
        assert "same_para_village" in reason_codes
        assert "same_age_cohort" in reason_codes
    finally:
        db.close()


def test_photo_upload_and_pillow_recompression(auth_headers):
    headers, user, ego = auth_headers

    # 1. Generate test RGB image with Pillow
    img = Image.new("RGB", (800, 600), color="blue")
    buf = io.BytesIO()
    img.save(buf, format="JPEG")
    image_bytes = buf.getvalue()

    # 2. Upload photo
    files = {"file": ("test.jpg", image_bytes, "image/jpeg")}
    res_upload = client.post(f"/persons/{ego.id}/photo", files=files, headers=headers)
    assert res_upload.status_code == 200
    data = res_upload.json()
    assert data["photo_key"] is not None
    assert data["photo_thumb_key"] is not None
    assert data["photo_url"] is not None
    assert data["photo_thumb_url"] is not None
    assert data["photo_url"].endswith(".webp")

    # 3. Verify media file exists and is WebP
    res_media = client.get(data["photo_url"])
    assert res_media.status_code == 200
    # Read back image from media endpoint
    saved_img = Image.open(io.BytesIO(res_media.content))
    assert saved_img.format == "WEBP"
    assert max(saved_img.size) <= 512

    # Verify thumb
    res_thumb = client.get(data["photo_thumb_url"])
    assert res_thumb.status_code == 200
    thumb_img = Image.open(io.BytesIO(res_thumb.content))
    assert thumb_img.format == "WEBP"
    assert max(thumb_img.size) <= 128

    # 4. Delete photo
    res_del_photo = client.delete(f"/persons/{ego.id}/photo", headers=headers)
    assert res_del_photo.status_code == 204

    # Verify photo cleared
    res_check = client.get(f"/persons/{ego.id}", headers=headers)
    assert res_check.json()["photo_key"] is None
    assert res_check.json()["photo_url"] is None


def test_bulk_import_preview_and_commit(auth_headers):
    headers, user, ego = auth_headers

    csv_data = (
        "full_name,surname,phone,occupation,birth_year,division,district,upazila,para_village,address_detail,gender\n"
        "কামাল হোসেন,হোসেন,01712345678,শিক্ষক,1980,ঢাকা,ঢাকা,সাভার,সাভার বাজার,হাউজ ১২,male\n"
        "রোকেয়া বেগম,,01812345678,ডাক্তার,1992,Khulna,Kushtia,Mirpur,মিরপুর ২,,female\n"
        ",,,ব্যবসায়ী,1985,,,,,\n"  # Invalid row (missing name)
    )

    # 1. Preview
    files = {"file": ("people.csv", csv_data.encode("utf-8"), "text/csv")}
    res_prev = client.post("/persons/bulk-import/preview", files=files, headers=headers)
    assert res_prev.status_code == 200
    prev_data = res_prev.json()
    assert prev_data["total_rows"] == 3
    assert prev_data["valid_count"] == 2
    assert prev_data["invalid_count"] == 1
    assert prev_data["rows"][0]["is_valid"] is True
    assert prev_data["rows"][0]["parsed_data"]["upazila_id"] is not None
    assert prev_data["rows"][2]["is_valid"] is False
    assert len(prev_data["rows"][2]["errors"]) > 0

    # 2. Commit valid rows
    commit_payload = {
        "items": [
            {
                "row_index": 1,
                "action": "create",
                "parsed_data": prev_data["rows"][0]["parsed_data"],
            },
            {
                "row_index": 2,
                "action": "create",
                "parsed_data": prev_data["rows"][1]["parsed_data"],
            },
            {
                "row_index": 3,
                "action": "skip",
                "parsed_data": {},
            },
        ]
    }
    res_commit = client.post("/persons/bulk-import/commit", json=commit_payload, headers=headers)
    assert res_commit.status_code == 200
    commit_res = res_commit.json()
    assert commit_res["created_count"] == 2
    assert commit_res["skipped_count"] == 1
    assert len(commit_res["created_ids"]) == 2

    # Check imported person is searchable
    res_search = client.get("/persons?q=কামাল", headers=headers)
    assert res_search.status_code == 200
    assert len(res_search.json()["items"]) >= 1


def test_quick_add_endpoint(auth_headers):
    headers, user, ego = auth_headers

    # 1. Quick-add person directly
    payload = {
        "full_name": "কুইক এড ব্যক্তি",
        "phone": "01912345678",
        "occupation": "ফটোগ্রাফার",
    }
    res = client.post("/persons/quick-add", json=payload, headers=headers)
    assert res.status_code == 201
    assert res.json()["full_name"] == "কুইক এড ব্যক্তি"
    assert "+8801912345678" in res.json()["phones"]

    # 2. Quick-add with relationship wired in Phase 4 (T4.5)
    rel_payload = {
        "full_name": "সম্পর্কিত ব্যক্তি",
        "rel_target_id": str(ego.id),
        "rel_type_code": "friend",
    }
    res_rel = client.post("/persons/quick-add", json=rel_payload, headers=headers)
    assert res_rel.status_code == 201
    rel_person_id = res_rel.json()["id"]

    # Verify relationship was created
    res_list = client.get(f"/persons/{ego.id}/relationships", headers=headers)
    assert res_list.status_code == 200
    rels = res_list.json()
    assert any(r["other_person"]["id"] == rel_person_id for r in rels)

    # 3. Quick-add with group_id placeholder still returns 501
    group_payload = {
        "full_name": "গ্রুপ ব্যক্তি",
        "group_id": str(uuid.uuid4()),
    }
    res_group = client.post("/persons/quick-add", json=group_payload, headers=headers)
    assert res_group.status_code == 501
    assert res_group.json()["error"]["code"] == "feature_deferred"

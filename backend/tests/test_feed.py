from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from app.core.db import SessionLocal
from app.core.deps import limiter
from app.core.security import create_access_token
from app.main import app
from app.models.group import FamilyGroup
from app.models.institution import Institution
from app.models.location import Location
from app.models.note import Note, NoteMention
from app.models.person import Person
from app.models.user import User
from app.utils.uuid7 import uuid7

client = TestClient(app)


@pytest.fixture(autouse=True)
def clean_db():
    limiter.enabled = False
    db = SessionLocal()
    try:
        db.query(NoteMention).delete()
        db.query(Note).delete()
        db.query(FamilyGroup).delete()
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
        db.query(NoteMention).delete()
        db.query(Note).delete()
        db.query(FamilyGroup).delete()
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
    db = SessionLocal()
    try:
        upz = (
            db.query(Location)
            .filter(Location.level == "upazila", Location.name_en == "Mirpur")
            .first()
        )
        assert upz is not None
        dist = db.query(Location).filter(Location.id == upz.parent_id).first()
        div = db.query(Location).filter(Location.id == dist.parent_id).first()
        return {
            "division_id": div.id,
            "district_id": dist.id,
            "upazila_id": upz.id,
        }
    finally:
        db.close()


def test_feed_tabs_smart_important_latest(auth_headers):
    db = SessionLocal()
    try:
        # Create person target
        p = Person(
            id=uuid7(),
            full_name="তারিকুল ইসলাম",
            gender="male",
            search_text="তারিকুল ইসলাম",
        )
        db.add(p)
        db.commit()
        p_id = p.id

        now = datetime.now(UTC)

        # Note 1: Normal note created 1 hour ago (rank_ts = now - 1h)
        n1 = Note(
            id=uuid7(),
            person_id=p_id,
            body="সাধারণ নোট",
            priority="normal",
            category="general",
            created_at=now - timedelta(hours=1),
            rank_ts=now - timedelta(hours=1),
            search_text="সাধারণ নোট",
        )

        # Note 2: Urgent note created 12 hours ago (rank_ts = created_at + 120h = now + 108h)
        n2 = Note(
            id=uuid7(),
            person_id=p_id,
            body="জরুরি মিটিং নোট",
            priority="urgent",
            category="meeting",
            created_at=now - timedelta(hours=12),
            rank_ts=(now - timedelta(hours=12)) + timedelta(hours=120),
            search_text="জরুরি মিটিং নোট",
        )

        # Note 3: Important note created 24 hours ago, resolved (rank_ts = created_at = now - 24h)
        n3 = Note(
            id=uuid7(),
            person_id=p_id,
            body="সমাধান করা নোট",
            priority="important",
            category="followup",
            is_resolved=True,
            resolved_at=now,
            created_at=now - timedelta(hours=24),
            rank_ts=now - timedelta(hours=24),
            search_text="সমাধান করা নোট",
        )

        db.add_all([n1, n2, n3])
        db.commit()

        # 1. Smart tab: ranked by rank_ts DESC
        # Expected order: n2 (urgent, boost +120h), then n1 (normal, -1h), then n3 (resolved, -24h)
        resp_smart = client.get("/api/v1/feed?tab=smart", headers=auth_headers)
        assert resp_smart.status_code == 200
        items_smart = resp_smart.json()["items"]
        assert len(items_smart) == 3
        assert items_smart[0]["id"] == str(n2.id)
        assert items_smart[1]["id"] == str(n1.id)
        assert items_smart[2]["id"] == str(n3.id)

        # 2. Important tab: filter NOT is_resolved AND priority in ('important', 'urgent')
        # Expected: only n2
        resp_imp = client.get("/api/v1/feed?tab=important", headers=auth_headers)
        assert resp_imp.status_code == 200
        items_imp = resp_imp.json()["items"]
        assert len(items_imp) == 1
        assert items_imp[0]["id"] == str(n2.id)

        # 3. Latest tab: ordered strictly by created_at DESC
        # Expected order: n1 (-1h), n2 (-12h), n3 (-24h)
        resp_latest = client.get("/api/v1/feed?tab=latest", headers=auth_headers)
        assert resp_latest.status_code == 200
        items_latest = resp_latest.json()["items"]
        assert len(items_latest) == 3
        assert items_latest[0]["id"] == str(n1.id)
        assert items_latest[1]["id"] == str(n2.id)
        assert items_latest[2]["id"] == str(n3.id)

    finally:
        db.close()


def test_feed_pagination_keyset_cursor(auth_headers):
    db = SessionLocal()
    try:
        p = Person(
            id=uuid7(),
            full_name="টেস্ট ব্যক্তি",
            gender="male",
            search_text="টেস্ট ব্যক্তি",
        )
        db.add(p)
        db.commit()

        base_time = datetime.now(UTC)
        created_notes = []
        for i in range(5):
            t = base_time - timedelta(minutes=i)
            note = Note(
                id=uuid7(),
                person_id=p.id,
                body=f"নোট নং {i}",
                priority="normal",
                category="general",
                created_at=t,
                rank_ts=t,
                search_text=f"নোট নং {i}",
            )
            created_notes.append(note)
        db.add_all(created_notes)
        db.commit()

        # Page 1: limit=2
        p1 = client.get("/api/v1/feed?limit=2", headers=auth_headers)
        assert p1.status_code == 200
        p1_data = p1.json()
        assert len(p1_data["items"]) == 2
        assert p1_data["next_cursor"] is not None

        # Page 2: limit=2 with cursor
        p2 = client.get(
            f"/api/v1/feed?limit=2&cursor={p1_data['next_cursor']}",
            headers=auth_headers,
        )
        assert p2.status_code == 200
        p2_data = p2.json()
        assert len(p2_data["items"]) == 2
        assert p2_data["next_cursor"] is not None

        # Page 3: limit=2 with cursor
        p3 = client.get(
            f"/api/v1/feed?limit=2&cursor={p2_data['next_cursor']}",
            headers=auth_headers,
        )
        assert p3.status_code == 200
        p3_data = p3.json()
        assert len(p3_data["items"]) == 1
        assert p3_data["next_cursor"] is None

        # Verify no duplicate notes across pages
        ids_p1 = {item["id"] for item in p1_data["items"]}
        ids_p2 = {item["id"] for item in p2_data["items"]}
        ids_p3 = {item["id"] for item in p3_data["items"]}
        assert len(ids_p1 | ids_p2 | ids_p3) == 5
        assert ids_p1.isdisjoint(ids_p2)
        assert ids_p2.isdisjoint(ids_p3)

    finally:
        db.close()


def test_feed_filters_person_category_location(auth_headers, sample_location_ids):
    db = SessionLocal()
    try:
        # Person with location
        p1 = Person(
            id=uuid7(),
            full_name="মিরপুরের বাসিন্দা",
            upazila_id=sample_location_ids["upazila_id"],
            district_id=sample_location_ids["district_id"],
            division_id=sample_location_ids["division_id"],
            search_text="মিরপুরের বাসিন্দা",
        )
        # Person without location
        p2 = Person(
            id=uuid7(),
            full_name="অন্য ব্যক্তি",
            search_text="অন্য ব্যক্তি",
        )
        # Institution with location
        inst = Institution(
            id=uuid7(),
            name="মিরপুর কলেজ",
            type="school",
            upazila_id=sample_location_ids["upazila_id"],
            district_id=sample_location_ids["district_id"],
            division_id=sample_location_ids["division_id"],
            search_text="মিরপুর কলেজ",
        )
        db.add_all([p1, p2, inst])
        db.commit()

        now = datetime.now(UTC)

        # Note targeting p1 (money category)
        n_p1 = Note(
            id=uuid7(),
            person_id=p1.id,
            body="পাওনা ৫০০ টাকা",
            category="money",
            amount=500.0,
            money_direction="receivable",
            created_at=now - timedelta(minutes=5),
            rank_ts=now - timedelta(minutes=5),
            search_text="পাওনা ৫০০ টাকা",
        )

        # Note targeting inst (general category)
        n_inst = Note(
            id=uuid7(),
            institution_id=inst.id,
            body="কলেজ মিটিং",
            category="general",
            created_at=now - timedelta(minutes=10),
            rank_ts=now - timedelta(minutes=10),
            search_text="কলেজ মিটিং",
        )

        # Note targeting p2 (meeting category) mentioning p1
        n_p2 = Note(
            id=uuid7(),
            person_id=p2.id,
            body=f"মিটিং উইথ @[{p1.full_name}](p:{p1.id})",
            category="meeting",
            created_at=now - timedelta(minutes=15),
            rank_ts=now - timedelta(minutes=15),
            search_text="মিটিং উইথ p1",
        )
        db.add_all([n_p1, n_inst, n_p2])
        db.flush()

        # Add mention
        mention = NoteMention(note_id=n_p2.id, person_id=p1.id)
        db.add(mention)
        db.commit()

        # 1. Filter by category=money -> returns n_p1
        res_cat = client.get("/api/v1/feed?category=money", headers=auth_headers)
        assert res_cat.status_code == 200
        assert len(res_cat.json()["items"]) == 1
        assert res_cat.json()["items"][0]["id"] == str(n_p1.id)
        assert float(res_cat.json()["items"][0]["amount"]) == 500.0
        assert res_cat.json()["items"][0]["money_direction"] == "receivable"

        # 2. Filter by person_id=p1 -> returns n_p1 (targeted) and n_p2 (mentioned)
        res_p1 = client.get(f"/api/v1/feed?person_id={p1.id}", headers=auth_headers)
        assert res_p1.status_code == 200
        p1_note_ids = {item["id"] for item in res_p1.json()["items"]}
        assert str(n_p1.id) in p1_note_ids
        assert str(n_p2.id) in p1_note_ids
        assert str(n_inst.id) not in p1_note_ids

        # 3. Filter by location: upazila_id -> returns n_p1 and n_inst (both in Mirpur)
        upz_id = sample_location_ids["upazila_id"]
        res_loc = client.get(f"/api/v1/feed?upazila_id={upz_id}", headers=auth_headers)
        assert res_loc.status_code == 200
        loc_note_ids = {item["id"] for item in res_loc.json()["items"]}
        assert str(n_p1.id) in loc_note_ids
        assert str(n_inst.id) in loc_note_ids
        assert str(n_p2.id) not in loc_note_ids

        # 4. Check snippet and mention formatting on n_p2
        feed_items = res_p1.json()["items"]
        p2_item = next(item for item in feed_items if item["id"] == str(n_p2.id))
        assert p2_item["target_type"] == "person"
        assert p2_item["target_name"] == "অন্য ব্যক্তি"
        assert f"@{p1.full_name}" in p2_item["snippet"]
        assert len(p2_item["mentions"]) == 1
        assert p2_item["mentions"][0]["person_id"] == str(p1.id)
        assert p2_item["mentions"][0]["name"] == p1.full_name

    finally:
        db.close()

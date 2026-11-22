import time
from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient

from app.core.db import SessionLocal
from app.core.deps import limiter
from app.core.security import create_access_token
from app.main import app
from app.models.group import FamilyGroup
from app.models.institution import Institution, PersonInstitution
from app.models.location import Location
from app.models.note import Note, NoteMention
from app.models.person import Person
from app.models.relationship import Relationship
from app.models.user import User
from app.schemas.person import PersonCreate
from app.schemas.relationship import RelationshipCreate
from app.services.persons import create_person
from app.services.relationships import create_relationship
from app.utils.uuid7 import uuid7

client = TestClient(app)


@pytest.fixture(autouse=True)
def clean_db():
    limiter.enabled = False
    db = SessionLocal()
    try:
        db.query(NoteMention).delete()
        db.query(Note).delete()
        db.query(Relationship).delete()
        db.query(PersonInstitution).delete()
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
        user = User(
            username="omniowner",
            password_hash="argon2id$testhash",
            failed_logins=0,
            locked_until=None,
        )
        db.add(user)
        db.flush()

        ego = create_person(
            PersonCreate(
                full_name="মূল সার্চ ইউজার",
                gender="male",
                is_self=True,
            ),
            db,
        )
        db.commit()
        token = create_access_token(user.id, user.username)
        return {"Authorization": f"Bearer {token}"}, user, ego.id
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


def create_test_person(full_name: str, phones=None, occupation=None, db=None, **kwargs) -> Person:
    should_close = False
    if db is None:
        db = SessionLocal()
        should_close = True
    try:
        return create_person(
            PersonCreate(
                full_name=full_name,
                phones=phones or [],
                occupation=occupation,
                gender="male",
                is_self=False,
                **kwargs,
            ),
            db,
        )
    finally:
        if should_close:
            db.close()


# ---------------------------------------------------------------------------
# 1. Empty and short queries (< 2 chars) (§9.2)
# ---------------------------------------------------------------------------


def test_omni_search_empty_and_short_queries(auth_headers):
    headers, _, _ = auth_headers

    # 1. Empty query
    res_empty = client.get("/search/omni?q=", headers=headers)
    assert res_empty.status_code == 200
    assert res_empty.json()["total"] == 0
    assert res_empty.json()["results"] == []

    # 2. Whitespace query
    res_ws = client.get("/search/omni?q=    ", headers=headers)
    assert res_ws.status_code == 200
    assert res_ws.json()["total"] == 0
    assert res_ws.json()["results"] == []

    # 3. Single-char token (< 2 chars) dropped -> returns empty
    res_single = client.get("/search/omni?q=a", headers=headers)
    assert res_single.status_code == 200
    assert res_single.json()["total"] == 0

    res_single_bn = client.get("/search/omni?q=ক", headers=headers)
    assert res_single_bn.status_code == 200
    assert res_single_bn.json()["total"] == 0


# ---------------------------------------------------------------------------
# 2. Multi-hit deduplication and total_matches count (§9.2)
# ---------------------------------------------------------------------------


def test_omni_search_multihit_deduplication(auth_headers):
    """A person appears once with multiple note hits and correct total_matches."""
    headers, _, _ = auth_headers
    db = SessionLocal()
    try:
        p = create_test_person("জাকিরুল হাসান", db=db)
        p_other = create_test_person("অন্য ব্যক্তি", db=db)

        # Create 3 notes on person p containing "জমি"
        now = datetime.now(UTC)
        n1 = Note(
            id=uuid7(),
            person_id=p.id,
            body="পৈতৃক জমি সংক্রান্ত দলিল রেজিস্ট্রি সম্পন্ন।",
            rank_ts=now,
            search_text="পৈতৃক জমি সংক্রান্ত দলিল রেজিস্ট্রি সম্পন্ন।",
        )
        n2 = Note(
            id=uuid7(),
            person_id=p.id,
            body="জমি খাজনা ও কর পরিশোধ করা হয়েছে।",
            rank_ts=now,
            search_text="জমি খাজনা ও কর পরিশোধ করা হয়েছে।",
        )
        n3 = Note(
            id=uuid7(),
            person_id=p.id,
            body="নতুন জমি ক্রয় করার প্রাথমিক আলোচনা।",
            rank_ts=now,
            search_text="নতুন জমি ক্রয় করার প্রাথমিক আলোচনা।",
        )

        # Note 4: on other person mentioning p
        n4 = Note(
            id=uuid7(),
            person_id=p_other.id,
            body=f"জমি সীমানা নির্ধারণ বৈঠকে @[{p.full_name}](p:{p.id}) উপস্থিত ছিলেন।",
            rank_ts=now,
            search_text="জমি সীমানা নির্ধারণ বৈঠক",
        )
        db.add_all([n1, n2, n3, n4])
        db.flush()

        mention = NoteMention(note_id=n4.id, person_id=p.id)
        db.add(mention)
        db.commit()

        # Query omni search for "জমি"
        res = client.get("/search/omni?q=জমি", headers=headers)
        assert res.status_code == 200
        data = res.json()
        assert data["total"] >= 1

        # Assert person p appears EXACTLY ONCE
        p_results = [r for r in data["results"] if r["person"]["id"] == str(p.id)]
        assert len(p_results) == 1, (
            "Person must appear exactly once despite multiple matching notes"
        )

        item = p_results[0]
        # total_matches includes the 3 notes on p + 1 mention note = 4 matches
        assert item["total_matches"] >= 4
        assert "note" in item["matched_fields"]
        assert "mention_note" in item["matched_fields"]

        # Snippets capped at 3
        assert len(item["snippets"]) <= 3
        for snip in item["snippets"]:
            assert "<mark>" in snip["text"]
            assert "</mark>" in snip["text"]
    finally:
        db.close()


# ---------------------------------------------------------------------------
# 3. Relationship-note and custom_label matching (§9.2)
# ---------------------------------------------------------------------------


def test_omni_search_relationship_note_and_custom_label(auth_headers):
    """Omni search matches custom_label and notes on relationships for both participants."""
    headers, _, _ = auth_headers
    db = SessionLocal()
    try:
        p1 = create_test_person("আহমেদ শরিফ", db=db)
        p2 = create_test_person("মাহমুদ করিম", db=db)

        # Create relationship with custom_label and note
        create_relationship(
            RelationshipCreate(
                person_x_id=p1.id,
                person_y_id=p2.id,
                type_code_x_to_y="partner",
                custom_label="পৈতৃক অংশীদার",
                note="রিয়েল এস্টেট প্রজেক্টের চুক্তিপত্র",
            ),
            db=db,
        )

        # 1. Search by custom_label "অংশীদার"
        res_label = client.get("/search/omni?q=অংশীদার", headers=headers)
        assert res_label.status_code == 200
        label_data = res_label.json()

        result_ids = {r["person"]["id"] for r in label_data["results"]}
        assert str(p1.id) in result_ids, "Participant 1 must match via relationship custom_label"
        assert str(p2.id) in result_ids, "Participant 2 must match via relationship custom_label"

        item1 = next(r for r in label_data["results"] if r["person"]["id"] == str(p1.id))
        assert "relationship_note" in item1["matched_fields"]
        assert any(s["source"] == "relationship_note" for s in item1["snippets"])

        # 2. Search by relationship note "এস্টেট"
        res_note = client.get("/search/omni?q=এস্টেট", headers=headers)
        assert res_note.status_code == 200
        note_data = res_note.json()
        note_result_ids = {r["person"]["id"] for r in note_data["results"]}
        assert str(p1.id) in note_result_ids
        assert str(p2.id) in note_result_ids
    finally:
        db.close()


# ---------------------------------------------------------------------------
# 4. Phone search by digit substring (§9.2)
# ---------------------------------------------------------------------------


def test_omni_search_phone_digit_substring(auth_headers):
    headers, _, _ = auth_headers
    db = SessionLocal()
    try:
        p = create_test_person("ফোন ইউজার", phones=["01712345678"], db=db)

        # 1. Search by digit substring "12345"
        res1 = client.get("/search/omni?q=12345", headers=headers)
        assert res1.status_code == 200
        results1 = res1.json()["results"]
        assert any(r["person"]["id"] == str(p.id) for r in results1)
        item1 = next(r for r in results1 if r["person"]["id"] == str(p.id))
        assert "phone" in item1["matched_fields"]
        assert item1["score"] >= 8.0  # OMNI_WEIGHT_PHONE_SUBSTRING = 8.0

        # 2. Search by Bengali numeral representation "১২৩৪৫"
        res_bn = client.get("/search/omni?q=১২৩৪৫", headers=headers)
        assert res_bn.status_code == 200
        results_bn = res_bn.json()["results"]
        assert any(r["person"]["id"] == str(p.id) for r in results_bn)
    finally:
        db.close()


# ---------------------------------------------------------------------------
# 5. Spelling-tolerant Bengali and English name matching (§9.2)
# ---------------------------------------------------------------------------


def test_omni_search_spelling_tolerant_name_matching(auth_headers):
    headers, _, _ = auth_headers
    db = SessionLocal()
    try:
        p = create_test_person("আশরাফুল ইসলাম", db=db)

        # 1. Exact name match (weight 10.0)
        res_exact = client.get("/search/omni?q=আশরাফুল", headers=headers)
        assert res_exact.status_code == 200
        r_exact = res_exact.json()["results"]
        assert any(r["person"]["id"] == str(p.id) for r in r_exact)
        item_exact = next(r for r in r_exact if r["person"]["id"] == str(p.id))
        assert "name" in item_exact["matched_fields"]
        assert item_exact["score"] >= 10.0

        # 2. Substring name match (weight 6.0)
        res_sub = client.get("/search/omni?q=আশরাফ", headers=headers)
        assert res_sub.status_code == 200
        r_sub = res_sub.json()["results"]
        assert any(r["person"]["id"] == str(p.id) for r in r_sub)

        # 3. Trigram similarity / minor typo (similarity >= 0.40)
        # "আশরাফল" vs "আশরাফুল"
        res_typo = client.get("/search/omni?q=আশরাফল", headers=headers)
        assert res_typo.status_code == 200
        r_typo = res_typo.json()["results"]
        assert any(r["person"]["id"] == str(p.id) for r in r_typo)
    finally:
        db.close()


# ---------------------------------------------------------------------------
# 6. Location resolution integration in omni search (§9.1, §9.2)
# ---------------------------------------------------------------------------


def test_omni_search_location_resolution_integration(auth_headers, sample_location_ids):
    headers, _, _ = auth_headers
    db = SessionLocal()
    try:
        p = create_test_person(
            "মিরপুরী বাসিন্দা",
            upazila_id=sample_location_ids["upazila_id"],
            district_id=sample_location_ids["district_id"],
            division_id=sample_location_ids["division_id"],
            db=db,
        )

        # Search by English location name "Mirpur"
        res_en = client.get("/search/omni?q=Mirpur", headers=headers)
        assert res_en.status_code == 200
        r_en = res_en.json()["results"]
        assert any(r["person"]["id"] == str(p.id) for r in r_en)
        item_en = next(r for r in r_en if r["person"]["id"] == str(p.id))
        assert "location" in item_en["matched_fields"]

        # Search by Bengali location name "মিরপুর"
        res_bn = client.get("/search/omni?q=মিরপুর", headers=headers)
        assert res_bn.status_code == 200
        r_bn = res_bn.json()["results"]
        assert any(r["person"]["id"] == str(p.id) for r in r_bn)
    finally:
        db.close()


# ---------------------------------------------------------------------------
# 7. Snippet generation: HTML escaping and <mark> tags (§9.2)
# ---------------------------------------------------------------------------


def test_omni_search_snippet_html_escaping_and_marks(auth_headers):
    """Snippets must have HTML-escaped characters and <mark> highlights."""
    headers, _, _ = auth_headers
    db = SessionLocal()
    try:
        p = create_test_person("আইনজীবী ব্যক্তি", db=db)

        # Note contains raw HTML special characters
        xss_body = "আইনজীবী <script>alert('xss')</script> & অংশীদার চুক্তি স্বাক্ষরিত হয়েছে।"
        now = datetime.now(UTC)
        note = Note(
            id=uuid7(),
            person_id=p.id,
            body=xss_body,
            rank_ts=now,
            search_text=xss_body,
        )
        db.add(note)
        db.commit()

        res = client.get("/search/omni?q=অংশীদার", headers=headers)
        assert res.status_code == 200
        item = next(r for r in res.json()["results"] if r["person"]["id"] == str(p.id))
        snippet = next(s for s in item["snippets"] if s["source"] == "note")

        # Must have mark tag around match
        assert "<mark>অংশীদার</mark>" in snippet["text"]

        # Must be HTML-escaped (no unescaped <script> tag)
        assert "<script>" not in snippet["text"]
        assert "&lt;script&gt;" in snippet["text"]
        assert "&amp;" in snippet["text"]
    finally:
        db.close()


# ---------------------------------------------------------------------------
# 8. Location search groups list (T7.4)
# ---------------------------------------------------------------------------


def test_location_search_groups_list(auth_headers, sample_location_ids):
    """GET /search/location collects family_groups matching location IDs or para_village."""
    headers, _, _ = auth_headers
    db = SessionLocal()
    try:
        # Create group with location
        group1 = FamilyGroup(
            id=uuid7(),
            name="মিরপুর চৌধুরী বংশ",
            kind="family",
            root_group_id=uuid7(),
            upazila_id=sample_location_ids["upazila_id"],
            district_id=sample_location_ids["district_id"],
            division_id=sample_location_ids["division_id"],
            para_village="দক্ষিণ পাইকপাড়া",
            search_text="মিরপুর চৌধুরী বংশ দক্ষিণ পাইকপাড়া",
        )
        db.add(group1)
        db.commit()

        # 1. Search by location name "Mirpur"
        res_loc = client.get("/search/location?q=Mirpur", headers=headers)
        assert res_loc.status_code == 200
        data_loc = res_loc.json()

        assert "groups" in data_loc
        assert data_loc["counts"]["groups"] >= 1
        group_ids = [g["id"] for g in data_loc["groups"]]
        assert str(group1.id) in group_ids

        # 2. Search by para_village "পাইকপাড়া"
        res_village = client.get("/search/location?q=পাইকপাড়া", headers=headers)
        assert res_village.status_code == 200
        data_v = res_village.json()
        group_ids_v = [g["id"] for g in data_v["groups"]]
        assert str(group1.id) in group_ids_v
    finally:
        db.close()


# ---------------------------------------------------------------------------
# 9. Omni search latency benchmark (< 500 ms target) (§9.2, T7.6)
# ---------------------------------------------------------------------------


def test_omni_search_latency_benchmark(auth_headers):
    """Measure Omni search p95 latency on 50 persons with notes and relationships (< 500 ms)."""
    headers, _, _ = auth_headers
    db = SessionLocal()
    try:
        # Populate dataset: 50 persons, each with notes and relationships
        base_persons = []
        for i in range(50):
            p = Person(
                id=uuid7(),
                full_name=f"নাগরিক {i} রহমান",
                nickname=f"ডাকনাম_{i}",
                occupation="ব্যবসায়ী" if i % 2 == 0 else "শিক্ষক",
                phones=[f"017100000{i:02d}"],
                search_text=f"নাগরিক {i} রহমান ডাকনাম_{i}",
            )
            base_persons.append(p)
        db.add_all(base_persons)
        db.flush()

        notes = []
        now = datetime.now(UTC)
        for i, p in enumerate(base_persons):
            n = Note(
                id=uuid7(),
                person_id=p.id,
                body=f"ব্যবসায়িক বিনিয়োগ আলোচনা {i} জমি সংক্রান্ত।",
                rank_ts=now,
                search_text=f"ব্যবসায়িক বিনিয়োগ আলোচনা {i} জমি সংক্রান্ত।",
            )
            notes.append(n)
        db.add_all(notes)
        db.commit()

        # Warm up
        client.get("/search/omni?q=নাগরিক", headers=headers)

        queries = [
            "রহমান",
            "বিনিয়োগ",
            "জমি",
            "01710",
            "শিক্ষক",
            "ব্যবসায়ী",
            "নাগরিক",
            "ডাকনাম",
            "আলোচনা",
            "রহমান বিনিয়োগ",
        ]

        latencies_ms = []
        for q in queries * 2:  # 20 queries total
            t0 = time.perf_counter()
            resp = client.get(f"/search/omni?q={q}", headers=headers)
            t1 = time.perf_counter()
            assert resp.status_code == 200
            latencies_ms.append((t1 - t0) * 1000)

        latencies_ms.sort()
        p50 = latencies_ms[len(latencies_ms) // 2]
        p95_idx = int(len(latencies_ms) * 0.95)
        p95 = latencies_ms[p95_idx]

        print(f"\nOmni search latency: p50={p50:.2f}ms, p95={p95:.2f}ms (target < 500ms)")
        assert p95 < 500.0, f"Omni search p95 latency must be < 500 ms, got {p95:.2f} ms"
    finally:
        db.close()

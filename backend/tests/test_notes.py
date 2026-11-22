import time
import uuid
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

from app.core.db import SessionLocal
from app.core.deps import limiter
from app.core.security import create_access_token
from app.main import app
from app.models.group import FamilyGroup
from app.models.institution import Institution
from app.models.note import Note, NoteMention
from app.models.person import Person
from app.models.user import User
from app.schemas.person import PersonCreate
from app.services.persons import create_person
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


@pytest.fixture
def auth_headers():
    db = SessionLocal()
    try:
        user = User(
            username="noteowner",
            password_hash="argon2id$testhash",
            failed_logins=0,
            locked_until=None,
        )
        db.add(user)
        db.flush()

        ego = create_person(
            PersonCreate(
                full_name="নোট ব্যবহারকারী",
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
# 1. Target validation (exactly one target) and Money note validation (§8.4)
# ---------------------------------------------------------------------------


def test_target_validation_and_money_rules(auth_headers):
    headers, _, _ = auth_headers
    db = SessionLocal()
    try:
        p1 = create_test_person("টার্গেট ব্যক্তি", db)

        inst = Institution(
            id=uuid7(),
            name="অগ্রণী ব্যাংক",
            type="bank",
            search_text="অগ্রণী ব্যাংক",
        )
        group = FamilyGroup(
            id=uuid7(),
            name="মিয়া পরিবার",
            kind="family",
            root_group_id=uuid7(),
            search_text="মিয়া পরিবার",
        )
        db.add_all([inst, group])
        db.commit()

        # 1. Zero targets -> 422
        res_zero = client.post("/notes", json={"body": "কোন টার্গেট নেই"}, headers=headers)
        assert res_zero.status_code == 422
        assert res_zero.json()["error"]["code"] == "invalid_target"

        # 2. Two targets -> 422
        res_two = client.post(
            "/notes",
            json={
                "person_id": str(p1.id),
                "institution_id": str(inst.id),
                "body": "দুইটি টার্গেট",
            },
            headers=headers,
        )
        assert res_two.status_code == 422
        assert res_two.json()["error"]["code"] == "invalid_target"

        # 3. Three targets -> 422
        res_three = client.post(
            "/notes",
            json={
                "person_id": str(p1.id),
                "institution_id": str(inst.id),
                "group_id": str(group.id),
                "body": "তিনটি টার্গেট",
            },
            headers=headers,
        )
        assert res_three.status_code == 422
        assert res_three.json()["error"]["code"] == "invalid_target"

        # 4. Non-existent person target -> 404
        res_missing_p = client.post(
            "/notes",
            json={"person_id": str(uuid.uuid4()), "body": "অস্তিত্বহীন ব্যক্তি"},
            headers=headers,
        )
        assert res_missing_p.status_code == 404
        assert res_missing_p.json()["error"]["code"] == "target_person_not_found"

        # 5. Non-existent institution target -> 404
        res_missing_i = client.post(
            "/notes",
            json={"institution_id": str(uuid.uuid4()), "body": "অস্তিত্বহীন প্রতিষ্ঠান"},
            headers=headers,
        )
        assert res_missing_i.status_code == 404
        assert res_missing_i.json()["error"]["code"] == "target_institution_not_found"

        # 6. Non-existent group target -> 404
        res_missing_g = client.post(
            "/notes",
            json={"group_id": str(uuid.uuid4()), "body": "অস্তিত্বহীন গ্রুপ"},
            headers=headers,
        )
        assert res_missing_g.status_code == 404
        assert res_missing_g.json()["error"]["code"] == "target_group_not_found"

        # 7. Valid single target for institution -> 201
        res_ok_i = client.post(
            "/notes",
            json={"institution_id": str(inst.id), "body": "ব্যাংক অ্যাকাউন্ট নোট"},
            headers=headers,
        )
        assert res_ok_i.status_code == 201

        # 8. Valid single target for group -> 201
        res_ok_g = client.post(
            "/notes",
            json={"group_id": str(group.id), "body": "পরিবার বৈঠক নোট"},
            headers=headers,
        )
        assert res_ok_g.status_code == 201

        # 9. Money note validation: amount without money_direction -> 422
        res_bad_money = client.post(
            "/notes",
            json={"person_id": str(p1.id), "body": "টাকা ধার", "amount": 5000.00},
            headers=headers,
        )
        assert res_bad_money.status_code == 422
        assert res_bad_money.json()["error"]["code"] == "missing_money_direction"

        # 10. Money note validation: amount with direction auto-promotes category from 'general' to 'money'
        res_money = client.post(
            "/notes",
            json={
                "person_id": str(p1.id),
                "body": "ব্যবসায়িক পাওনা",
                "amount": 10000.50,
                "money_direction": "receivable",
                "category": "general",
            },
            headers=headers,
        )
        assert res_money.status_code == 201
        data_money = res_money.json()
        assert data_money["category"] == "money"
        assert Decimal(str(data_money["amount"])) == Decimal("10000.50")
        assert data_money["money_direction"] == "receivable"
    finally:
        db.close()


# ---------------------------------------------------------------------------
# 2. Time-boost virtual ranking scenarios & resolution (§8.5)
# ---------------------------------------------------------------------------


def test_time_boost_ranking_scenarios_and_resolution(auth_headers):
    """An urgent note outranks newer normal notes for 5 days then sinks; resolving drops boost immediately."""
    headers, _, _ = auth_headers
    db = SessionLocal()
    try:
        p = create_test_person("র‌্যাংক টার্গেট", db)
        p_id = p.id

        now = datetime.now(UTC)

        # Scenario setup:
        # Note U: Urgent note created 4 days ago (96h ago). Unresolved boost is +120h.
        # rank_ts = created_at + 120h = (now - 96h) + 120h = now + 24h
        u_id = uuid7()
        n_urgent = Note(
            id=u_id,
            person_id=p_id,
            body="জরুরি কাজ",
            priority="urgent",
            category="general",
            created_at=now - timedelta(hours=96),
            rank_ts=(now - timedelta(hours=96)) + timedelta(hours=120),
            search_text="জরুরি কাজ",
        )

        # Note N1: Normal note created 2 days ago (48h ago). Normal boost is +0h.
        # rank_ts = created_at = now - 48h
        n1_id = uuid7()
        n_normal1 = Note(
            id=n1_id,
            person_id=p_id,
            body="স্বাভাবিক নোট ১",
            priority="normal",
            category="general",
            created_at=now - timedelta(hours=48),
            rank_ts=now - timedelta(hours=48),
            search_text="স্বাভাবিক নোট ১",
        )

        # Note N2: Normal note created 1 hour ago. Normal boost is +0h.
        # rank_ts = created_at = now - 1h
        n2_id = uuid7()
        n_normal2 = Note(
            id=n2_id,
            person_id=p_id,
            body="স্বাভাবিক নোট ২ (সদ্য প্রস্তুত)",
            priority="normal",
            category="general",
            created_at=now - timedelta(hours=1),
            rank_ts=now - timedelta(hours=1),
            search_text="স্বাভাবিক নোট ২",
        )

        # Note U_old: Urgent note created 7 days ago (168h ago). Past the 120h boost window!
        # rank_ts = (now - 168h) + 120h = now - 48h
        u_old_id = uuid7()
        n_urgent_old = Note(
            id=u_old_id,
            person_id=p_id,
            body="পুরাতন জরুরি কাজ (৫ দিন পার হয়েছে)",
            priority="urgent",
            category="general",
            created_at=now - timedelta(hours=168),
            rank_ts=(now - timedelta(hours=168)) + timedelta(hours=120),
            search_text="পুরাতন জরুরি কাজ",
        )

        db.add_all([n_urgent, n_normal1, n_normal2, n_urgent_old])
        db.commit()

        # Step 1: Query smart feed.
        # In smart feed, n_urgent (rank_ts = now + 24h) outranks n_normal2 (now - 1h) even though n_normal2 is 95 hours newer!
        # And n_urgent_old (now - 48h) has naturally sunk behind n_normal2 (now - 1h)!
        resp_smart = client.get("/feed?tab=smart", headers=headers)
        assert resp_smart.status_code == 200
        items = resp_smart.json()["items"]
        smart_ids = [item["id"] for item in items]

        # First item must be the urgent note (n_urgent)
        assert smart_ids[0] == str(u_id), "Urgent note within 5-day boost must appear first"
        # Second item must be the newer normal note (n_normal2)
        assert smart_ids[1] == str(n2_id)
        # Sunk urgent note (n_urgent_old) appears after n_normal2
        assert smart_ids.index(str(n2_id)) < smart_ids.index(str(u_old_id))

        # Step 2: Resolving drops boost immediately to created_at
        res_resolve = client.post(
            f"/notes/{u_id}/resolve", json={"is_resolved": True}, headers=headers
        )
        assert res_resolve.status_code == 200
        resolved_note = res_resolve.json()
        assert resolved_note["is_resolved"] is True
        dt_created = datetime.fromisoformat(resolved_note["created_at"])
        dt_rank = datetime.fromisoformat(resolved_note["rank_ts"])
        assert abs((dt_rank - dt_created).total_seconds()) < 2, (
            "rank_ts must drop to created_at upon resolution"
        )

        # Step 3: Query smart feed again after resolution
        # Now n_urgent (created 96h ago, rank_ts now - 96h) immediately drops below n_normal2 (now - 1h) and n_normal1 (now - 48h)!
        resp_smart2 = client.get("/feed?tab=smart", headers=headers)
        assert resp_smart2.status_code == 200
        items2 = resp_smart2.json()["items"]
        smart2_ids = [item["id"] for item in items2]

        assert smart2_ids[0] == str(n2_id), (
            "New normal note now ranks higher than resolved urgent note"
        )
        assert smart2_ids.index(str(n2_id)) < smart2_ids.index(str(u_id)), (
            "Resolved urgent note must sink below recent normal note"
        )
        assert smart2_ids.index(str(n1_id)) < smart2_ids.index(str(u_id)), (
            "Resolved urgent note must sink below older normal note"
        )
    finally:
        db.close()


# ---------------------------------------------------------------------------
# 3. Mentions rebuild after note update (§8.4)
# ---------------------------------------------------------------------------


def test_mentions_rebuild_after_note_edit(auth_headers):
    """Verify that editing note body synchronizes note_mentions rows (additions and removals)."""
    headers, _, _ = auth_headers
    db = SessionLocal()
    try:
        target = create_test_person("টার্গেট ব্যক্তি", db)
        p_a = create_test_person("ব্যক্তি এ", db)
        p_b = create_test_person("ব্যক্তি বি", db)
        p_c = create_test_person("ব্যক্তি সি", db)

        # 1. Create note mentioning person A
        body1 = f"বৈঠকে উপস্থিত ছিলেন @[{p_a.full_name}](p:{p_a.id})।"
        res1 = client.post(
            "/notes",
            json={"person_id": str(target.id), "body": body1},
            headers=headers,
        )
        assert res1.status_code == 201
        note_id = uuid.UUID(res1.json()["id"])

        mentions1 = db.query(NoteMention).filter(NoteMention.note_id == note_id).all()
        assert len(mentions1) == 1
        assert mentions1[0].person_id == p_a.id

        # 2. Update note body to mention person A and person B
        body2 = (
            f"বৈঠকে @[{p_a.full_name}](p:{p_a.id}) এবং @[{p_b.full_name}](p:{p_b.id}) উপস্থিত ছিলেন।"
        )
        res2 = client.patch(f"/notes/{note_id}", json={"body": body2}, headers=headers)
        assert res2.status_code == 200

        mentions2 = db.query(NoteMention).filter(NoteMention.note_id == note_id).all()
        assert len(mentions2) == 2
        p_ids_2 = {m.person_id for m in mentions2}
        assert p_a.id in p_ids_2
        assert p_b.id in p_ids_2

        # 3. Update note body to replace person A with person C (removes A, keeps B, adds C)
        body3 = f"বৈঠকে @[{p_b.full_name}](p:{p_b.id}) এবং @[{p_c.full_name}](p:{p_c.id}) ছিলেন।"
        res3 = client.patch(f"/notes/{note_id}", json={"body": body3}, headers=headers)
        assert res3.status_code == 200

        mentions3 = db.query(NoteMention).filter(NoteMention.note_id == note_id).all()
        assert len(mentions3) == 2
        p_ids_3 = {m.person_id for m in mentions3}
        assert p_a.id not in p_ids_3
        assert p_b.id in p_ids_3
        assert p_c.id in p_ids_3

        # 4. Remove all mentions from note
        body4 = "কেউ উপস্থিত ছিলেন না, সাধারণ নোট।"
        res4 = client.patch(f"/notes/{note_id}", json={"body": body4}, headers=headers)
        assert res4.status_code == 200

        mentions4 = db.query(NoteMention).filter(NoteMention.note_id == note_id).all()
        assert len(mentions4) == 0
    finally:
        db.close()


# ---------------------------------------------------------------------------
# 4. Profile sort: pinned, urgent/important unresolved, created_at DESC (§8.5)
# ---------------------------------------------------------------------------


def test_profile_sort_tier_priority_and_cursor(auth_headers):
    """Profile sort order: is_pinned DESC, urgent unresolved (0), important unresolved (1), others (2), created_at DESC."""
    headers, _, _ = auth_headers
    db = SessionLocal()
    try:
        p = create_test_person("প্রোফাইল পারসন", db)

        # 1. Normal note (created 10h ago)
        res_norm_old = client.post(
            "/notes",
            json={"person_id": str(p.id), "body": "স্বাভাবিক পুরাতন নোট", "priority": "normal"},
            headers=headers,
        )
        id_norm_old = res_norm_old.json()["id"]

        # 2. Urgent unresolved note (created 8h ago)
        res_urg_unres = client.post(
            "/notes",
            json={"person_id": str(p.id), "body": "জরুরি অনুত্তীর্ণ নোট", "priority": "urgent"},
            headers=headers,
        )
        id_urg_unres = res_urg_unres.json()["id"]

        # 3. Important unresolved note (created 6h ago)
        res_imp_unres = client.post(
            "/notes",
            json={"person_id": str(p.id), "body": "গুরুত্বপূর্ণ অনুত্তীর্ণ নোট", "priority": "important"},
            headers=headers,
        )
        id_imp_unres = res_imp_unres.json()["id"]

        # 4. Urgent resolved note (created 4h ago)
        res_urg_res = client.post(
            "/notes",
            json={"person_id": str(p.id), "body": "জরুরি সমাধানকৃত নোট", "priority": "urgent"},
            headers=headers,
        )
        id_urg_res = res_urg_res.json()["id"]
        client.post(f"/notes/{id_urg_res}/resolve", json={"is_resolved": True}, headers=headers)

        # 5. Normal newer note (created 2h ago)
        res_norm_new = client.post(
            "/notes",
            json={"person_id": str(p.id), "body": "স্বাভাবিক নতুন নোট", "priority": "normal"},
            headers=headers,
        )
        id_norm_new = res_norm_new.json()["id"]

        # 6. Pinned normal note (created 12h ago)
        res_pinned = client.post(
            "/notes",
            json={
                "person_id": str(p.id),
                "body": "পিন করা নোট",
                "priority": "normal",
                "is_pinned": True,
            },
            headers=headers,
        )
        id_pinned = res_pinned.json()["id"]

        # Expected profile order:
        # Tier 0 (pinned): id_pinned
        # Tier 1 (unresolved urgent): id_urg_unres
        # Tier 2 (unresolved important): id_imp_unres
        # Tier 3 (others, created_at DESC): id_norm_new (2h ago) > id_urg_res (4h ago) > id_norm_old (10h ago)
        expected_ids = [
            id_pinned,
            id_urg_unres,
            id_imp_unres,
            id_norm_new,
            id_urg_res,
            id_norm_old,
        ]

        # Fetch all
        res_all = client.get(f"/persons/{p.id}/notes?limit=10", headers=headers)
        assert res_all.status_code == 200
        actual_ids = [n["id"] for n in res_all.json()["items"]]
        assert actual_ids == expected_ids

        # Test pagination continuity across tiers (limit=2 per page)
        p1 = client.get(f"/persons/{p.id}/notes?limit=2", headers=headers).json()
        assert [n["id"] for n in p1["items"]] == expected_ids[0:2]
        c1 = p1["next_cursor"]
        assert c1 is not None

        p2 = client.get(f"/persons/{p.id}/notes?limit=2&cursor={c1}", headers=headers).json()
        assert [n["id"] for n in p2["items"]] == expected_ids[2:4]
        c2 = p2["next_cursor"]
        assert c2 is not None

        p3 = client.get(f"/persons/{p.id}/notes?limit=2&cursor={c2}", headers=headers).json()
        assert [n["id"] for n in p3["items"]] == expected_ids[4:6]
        c3 = p3["next_cursor"]
        assert (
            c3 is None
            or len(
                client.get(f"/persons/{p.id}/notes?limit=2&cursor={c3}", headers=headers).json()[
                    "items"
                ]
            )
            == 0
        )
    finally:
        db.close()


# ---------------------------------------------------------------------------
# 5. Feed cursor continuity with 1,000 notes & 6. Latency Benchmark (< 250ms)
# ---------------------------------------------------------------------------


def test_feed_cursor_continuity_and_latency_benchmark(auth_headers):
    """Verify keyset pagination continuity across 1,000 notes (no duplicates, no gaps) and measure p95 latency."""
    headers, _, _ = auth_headers
    db = SessionLocal()
    try:
        target_person = Person(
            id=uuid7(),
            full_name="লার্জ ফিড ব্যক্তি",
            gender="male",
            search_text="লার্জ ফিড ব্যক্তি",
        )
        db.add(target_person)
        db.flush()

        base_time = datetime.now(UTC)

        # Generate 1,000 notes with unique staggered timestamps and priorities
        notes_batch = []
        for i in range(1000):
            t = base_time - timedelta(seconds=i * 15)
            prio = "urgent" if i % 20 == 0 else ("important" if i % 10 == 0 else "normal")
            boost = (
                timedelta(hours=120)
                if prio == "urgent"
                else (timedelta(hours=48) if prio == "important" else timedelta(0))
            )
            note = Note(
                id=uuid7(),
                person_id=target_person.id,
                body=f"নোট সূচক {i} বিবরণ",
                priority=prio,
                category="general" if i % 5 != 0 else "meeting",
                created_at=t,
                rank_ts=t + boost,
                search_text=f"নোট সূচক {i}",
            )
            notes_batch.append(note)

        db.bulk_save_objects(notes_batch)
        db.commit()

        # --- Test Keyset Cursor Continuity across 10 pages of 100 items ---
        collected_ids = []
        cursor = None
        latencies_ms = []

        # Warm up request
        client.get("/feed?limit=100&tab=smart", headers=headers)

        page_count = 0
        while True:
            url = "/feed?limit=100&tab=smart" + (f"&cursor={cursor}" if cursor else "")
            t_start = time.perf_counter()
            resp = client.get(url, headers=headers)
            t_end = time.perf_counter()

            latencies_ms.append((t_end - t_start) * 1000)
            assert resp.status_code == 200
            data = resp.json()

            items = data["items"]
            if not items:
                break

            for it in items:
                collected_ids.append(it["id"])

            cursor = data.get("next_cursor")
            page_count += 1
            if not cursor or page_count >= 15:
                break

        # Continuity assertions
        assert len(collected_ids) == 1000, (
            f"Expected exactly 1,000 notes collected, got {len(collected_ids)}"
        )
        unique_ids = set(collected_ids)
        assert len(unique_ids) == 1000, (
            "Must contain 0 duplicate note IDs across paginated responses"
        )

        # --- Latency Benchmark Verification ---
        latencies_ms.sort()
        p50 = latencies_ms[len(latencies_ms) // 2]
        p95_index = int(len(latencies_ms) * 0.95)
        p95 = latencies_ms[p95_index]

        print(
            f"\nFeed latency on 1,000 notes: p50={p50:.2f}ms, p95={p95:.2f}ms, pages={page_count}"
        )
        assert p95 < 250.0, f"Feed latency p95 must be < 250 ms, observed {p95:.2f} ms"

        # Verify latest tab pagination continuity
        resp_latest_p1 = client.get("/feed?limit=50&tab=latest", headers=headers).json()
        assert len(resp_latest_p1["items"]) == 50
        c_lat1 = resp_latest_p1["next_cursor"]
        assert c_lat1 is not None

        resp_latest_p2 = client.get(
            f"/feed?limit=50&tab=latest&cursor={c_lat1}", headers=headers
        ).json()
        assert len(resp_latest_p2["items"]) == 50
        ids_lp1 = {it["id"] for it in resp_latest_p1["items"]}
        ids_lp2 = {it["id"] for it in resp_latest_p2["items"]}
        assert ids_lp1.isdisjoint(ids_lp2), "Latest tab cursor pages must have disjoint ID sets"
    finally:
        db.close()

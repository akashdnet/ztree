import uuid
from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient

from app.core.db import SessionLocal
from app.core.security import create_access_token
from app.main import app
from app.models.note import Note
from app.models.person import Person
from app.models.relationship import Relationship
from app.models.user import User


def get_auth_client() -> tuple[TestClient, User]:
    db = SessionLocal()
    try:
        user = db.query(User).filter(User.username == "owner").first()
        if not user:
            from app.core.security import hash_password

            user = User(
                username="owner",
                password_hash=hash_password("ownerpassword123"),
            )
            db.add(user)
            db.commit()
            db.refresh(user)

        token = create_access_token(user_id=user.id, username=user.username)
        client = TestClient(app)
        client.headers.update({"Authorization": f"Bearer {token}"})
        return client, user
    finally:
        db.close()


def test_sync_pull_initial_and_pagination():
    """Verify pull delta returns changes ordered by sync_seq with pagination support (§14.1)."""
    client, _ = get_auth_client()
    db = SessionLocal()
    try:
        # Create test person and note
        p = Person(
            id=uuid.uuid4(),
            full_name="Sync Test Person",
            is_self=False,
            search_text="sync test person",
        )
        db.add(p)
        db.commit()

        n = Note(
            id=uuid.uuid4(),
            person_id=p.id,
            body="Delta sync note check",
            priority="normal",
            category="general",
            rank_ts=datetime.now(UTC),
            search_text="delta sync note",
        )
        db.add(n)
        db.commit()

        # Pull all changes since 0
        res = client.get("/api/v1/sync/pull?since=0&limit=500")
        assert res.status_code == 200
        data = res.json()
        assert "changes" in data
        assert "next_since" in data
        assert "has_more" in data
        assert len(data["changes"]) >= 2

        # Check entity types
        entities = {c["entity"] for c in data["changes"]}
        assert "persons" in entities
        assert "notes" in entities

        # Verify items are sorted by sync_seq ascending
        seqs = [c["sync_seq"] for c in data["changes"]]
        assert seqs == sorted(seqs)

        # Test small limit pagination
        res_page = client.get("/api/v1/sync/pull?since=0&limit=1")
        assert res_page.status_code == 200
        p_data = res_page.json()
        assert len(p_data["changes"]) == 1
        assert p_data["has_more"] is True
        next_s = p_data["next_since"]
        assert next_s > 0

        # Pull next page
        res_page2 = client.get(f"/api/v1/sync/pull?since={next_s}&limit=500")
        assert res_page2.status_code == 200
        p2_data = res_page2.json()
        assert len(p2_data["changes"]) >= 1
    finally:
        db.close()


def test_sync_push_two_client_concurrent_lww():
    """Simulate two clients concurrently modifying the same person; newer timestamp wins (LWW)."""
    client, _ = get_auth_client()
    db = SessionLocal()
    try:
        t0 = datetime(2026, 2, 1, 10, 0, 0, tzinfo=UTC)
        p = Person(
            id=uuid.uuid4(),
            full_name="Concurrent Target",
            nickname="Original",
            created_at=t0,
            updated_at=t0,
            search_text="concurrent target original",
        )
        db.add(p)
        db.commit()

        # Client 1 updates nickname to 'Leader' at T2 (newer)
        t_c1 = datetime(2026, 2, 1, 12, 0, 0, tzinfo=UTC)
        push_c1 = {
            "device_id": "client-1-iphone",
            "changes": [
                {
                    "entity": "persons",
                    "id": str(p.id),
                    "op": "upsert",
                    "updated_at": t_c1.isoformat(),
                    "data": {
                        "full_name": "Concurrent Target",
                        "nickname": "Leader",
                    },
                }
            ],
        }
        res1 = client.post("/api/v1/sync/push", json=push_c1)
        assert res1.status_code == 200
        res1_json = res1.json()
        assert res1_json["results"][0]["status"] == "applied"

        # Verify server state is Leader
        db.expire_all()
        reloaded = db.query(Person).filter(Person.id == p.id).first()
        assert reloaded.nickname == "Leader"

        # Client 2 had an offline edit at T1 (11:00 UTC, older than Client 1's 12:00)
        t_c2 = datetime(2026, 2, 1, 11, 0, 0, tzinfo=UTC)
        push_c2 = {
            "device_id": "client-2-pixel",
            "changes": [
                {
                    "entity": "persons",
                    "id": str(p.id),
                    "op": "upsert",
                    "updated_at": t_c2.isoformat(),
                    "data": {
                        "full_name": "Concurrent Target",
                        "nickname": "Follower",
                    },
                }
            ],
        }
        res2 = client.post("/api/v1/sync/push", json=push_c2)
        assert res2.status_code == 200
        res2_json = res2.json()
        # Stale conflict: server has newer timestamp
        assert res2_json["results"][0]["status"] == "stale"

        # Server state MUST still be Leader
        db.expire_all()
        reloaded2 = db.query(Person).filter(Person.id == p.id).first()
        assert reloaded2.nickname == "Leader"
    finally:
        db.close()


def test_sync_push_delete_vs_edit_conflict():
    """Verify delete vs edit conflict: newer timestamp wins, whether edit or delete."""
    client, _ = get_auth_client()
    db = SessionLocal()
    try:
        t0 = datetime(2026, 3, 1, 8, 0, 0, tzinfo=UTC)
        p = Person(
            id=uuid.uuid4(),
            full_name="Delete Target",
            created_at=t0,
            updated_at=t0,
            search_text="delete target",
        )
        db.add(p)
        db.commit()

        # Client 1 deletes the person at T2 (10:00 UTC)
        t_del = datetime(2026, 3, 1, 10, 0, 0, tzinfo=UTC)
        push_del = {
            "device_id": "client-1",
            "changes": [
                {
                    "entity": "persons",
                    "id": str(p.id),
                    "op": "delete",
                    "updated_at": t_del.isoformat(),
                    "data": {},
                }
            ],
        }
        res_del = client.post("/api/v1/sync/push", json=push_del)
        assert res_del.status_code == 200
        assert res_del.json()["results"][0]["status"] == "applied"

        db.expire_all()
        p_del = db.query(Person).filter(Person.id == p.id).first()
        assert p_del.deleted_at is not None

        # Client 2 pushes edit made at T1 (09:00 UTC, before delete) -> stale
        t_old_edit = datetime(2026, 3, 1, 9, 0, 0, tzinfo=UTC)
        push_old = {
            "device_id": "client-2",
            "changes": [
                {
                    "entity": "persons",
                    "id": str(p.id),
                    "op": "upsert",
                    "updated_at": t_old_edit.isoformat(),
                    "data": {"nickname": "Revived Attempt 1"},
                }
            ],
        }
        res_old = client.post("/api/v1/sync/push", json=push_old)
        assert res_old.status_code == 200
        assert res_old.json()["results"][0]["status"] == "stale"

        # Client 2 pushes edit made at T3 (11:00 UTC, after delete) -> edit wins and un-deletes!
        t_new_edit = datetime(2026, 3, 1, 11, 0, 0, tzinfo=UTC)
        push_new = {
            "device_id": "client-2",
            "changes": [
                {
                    "entity": "persons",
                    "id": str(p.id),
                    "op": "upsert",
                    "updated_at": t_new_edit.isoformat(),
                    "data": {
                        "full_name": "Delete Target",
                        "nickname": "Successfully Restored",
                    },
                }
            ],
        }
        res_new = client.post("/api/v1/sync/push", json=push_new)
        assert res_new.status_code == 200
        assert res_new.json()["results"][0]["status"] == "applied"

        db.expire_all()
        p_restored = db.query(Person).filter(Person.id == p.id).first()
        assert p_restored.deleted_at is None
        assert p_restored.nickname == "Successfully Restored"
    finally:
        db.close()


def test_sync_push_offline_create_and_derived_computation():
    """Verify offline creation of Person and Note populates derived fields (search_text, rank_ts, mentions)."""
    client, _ = get_auth_client()
    db = SessionLocal()
    try:
        t_now = datetime.now(UTC)
        person_id = uuid.uuid4()
        mentioned_person_id = uuid.uuid4()
        note_id = uuid.uuid4()

        push_offline = {
            "device_id": "client-offline-tablet",
            "changes": [
                # Dependent note placed BEFORE person in incoming payload to test server dependency ordering
                {
                    "entity": "notes",
                    "id": str(note_id),
                    "op": "upsert",
                    "updated_at": t_now.isoformat(),
                    "data": {
                        "person_id": str(person_id),
                        "priority": "urgent",
                        "category": "meeting",
                        "body": f"Urgent offline note with @[Tarek Bhai](p:{mentioned_person_id})",
                    },
                },
                {
                    "entity": "persons",
                    "id": str(person_id),
                    "op": "upsert",
                    "updated_at": t_now.isoformat(),
                    "data": {
                        "full_name": "Offline Doctor",
                        "occupation": "Surgeon",
                    },
                },
                {
                    "entity": "persons",
                    "id": str(mentioned_person_id),
                    "op": "upsert",
                    "updated_at": t_now.isoformat(),
                    "data": {
                        "full_name": "Tarek Bhai",
                    },
                },
            ],
        }

        res = client.post("/api/v1/sync/push", json=push_offline)
        assert res.status_code == 200
        results = res.json()["results"]
        # All 3 should be applied
        assert all(r["status"] == "applied" for r in results)

        db.expire_all()
        created_person = db.query(Person).filter(Person.id == person_id).first()
        assert created_person is not None
        assert "surgeon" in created_person.search_text.lower()

        created_note = db.query(Note).filter(Note.id == note_id).first()
        assert created_note is not None
        assert created_note.rank_ts is not None
        assert created_note.priority == "urgent"
    finally:
        db.close()


def test_sync_push_missing_parent_rejection():
    """Verify dependent entity push is rejected if parent entity does not exist (§14.1)."""
    client, _ = get_auth_client()
    non_existent_id = uuid.uuid4()

    push_orphan = {
        "device_id": "client-mobile",
        "changes": [
            {
                "entity": "notes",
                "id": str(uuid.uuid4()),
                "op": "upsert",
                "updated_at": datetime.now(UTC).isoformat(),
                "data": {
                    "person_id": str(non_existent_id),
                    "priority": "normal",
                    "category": "general",
                    "body": "Orphan note",
                },
            },
            {
                "entity": "relationships",
                "id": str(uuid.uuid4()),
                "op": "upsert",
                "updated_at": datetime.now(UTC).isoformat(),
                "data": {
                    "person_a_id": str(non_existent_id),
                    "person_b_id": str(uuid.uuid4()),
                    "category": "social",
                    "type_code": "friend",
                    "strength": 3,
                },
            },
        ],
    }

    res = client.post("/api/v1/sync/push", json=push_orphan)
    assert res.status_code == 200
    results = res.json()["results"]
    assert len(results) == 2
    for r in results:
        assert r["status"] == "rejected"
        assert r["reason"] == "missing_parent"

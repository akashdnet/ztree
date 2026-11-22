"""Unit tests for Encrypted Backup & Restore (§14.2, T13.1).

Verifies:
1. Export streaming with Argon2id + AES-256-GCM framing.
2. Round-trip restore in 'replace' mode with row-level equality.
3. Round-trip restore in 'merge' mode with LWW (Last-Write-Wins).
4. Tamper detection: flipping any byte causes immediate rejection (400 bad_backup).
5. Wrong password causes immediate rejection (400 bad_backup).
6. Invalid owner confirmation password rejected (401 invalid_owner_password).
"""

from datetime import UTC, datetime, timedelta
import io
import uuid
import pytest
from fastapi.testclient import TestClient

from app.core.db import SessionLocal
from app.core.deps import get_current_user, limiter
from app.core.security import hash_password
from app.graph.store import get_graph_store
from app.main import app
from app.models.institution import Institution, PersonInstitution
from app.models.note import Note, NoteMention
from app.models.person import Person
from app.models.relationship import Relationship
from app.models.user import User

client = TestClient(app)

TEST_OWNER_PASS = "OwnerSecretPass123"
BACKUP_PASS = "MyStrongBackupPass123"


@pytest.fixture(autouse=True)
def clean_db():
    limiter.enabled = False
    store = get_graph_store()
    store._version = -1
    store._last_check = 0.0

    db = SessionLocal()
    try:
        db.query(NoteMention).delete()
        db.query(Note).delete()
        db.query(PersonInstitution).delete()
        db.query(Institution).delete()
        db.query(Relationship).delete()
        db.query(Person).delete()
        db.query(User).delete()
        db.commit()

        # Create authenticated owner user
        owner_user = User(
            id=uuid.uuid4(),
            username="owner_user",
            password_hash=hash_password(TEST_OWNER_PASS),
        )
        db.add(owner_user)
        db.commit()
        db.refresh(owner_user)

        app.dependency_overrides[get_current_user] = lambda: owner_user
    finally:
        db.close()

    yield
    app.dependency_overrides.pop(get_current_user, None)


def test_backup_export_and_replace_roundtrip():
    """Verify export -> wipe -> restore (replace) preserves full row equality and rebuilds derived fields."""
    db = SessionLocal()
    try:
        # 1. Seed initial database data
        p1 = Person(
            id=uuid.uuid4(),
            full_name="Mahmudul Hasan",
            surname="Hasan",
            nickname="Mahmud",
            phones=["01711223344"],
            occupation="Software Architect",
            is_self=True,
            search_text="mahmudul hasan mahmud",
        )
        p2 = Person(
            id=uuid.uuid4(),
            full_name="Farhana Ahmed",
            phones=["01811223344"],
            occupation="Doctor",
            search_text="farhana ahmed",
        )
        db.add_all([p1, p2])
        db.commit()

        rel = Relationship(
            id=uuid.uuid4(),
            person_a_id=p1.id if p1.id < p2.id else p2.id,
            person_b_id=p2.id if p1.id < p2.id else p1.id,
            category="social",
            type_code="friend",
            strength=4,
            status="active",
        )
        inst = Institution(id=uuid.uuid4(), name="Dhaka Medical College", type="hospital")
        db.add_all([rel, inst])
        db.commit()

        # Note mentioning p2
        note = Note(
            id=uuid.uuid4(),
            person_id=p1.id,
            category="meeting",
            priority="urgent",
            body=f"Important meeting with @[Farhana Ahmed](p:{p2.id}) regarding clinic project",
            amount=25000.0,
            money_direction="receivable",
            rank_ts=datetime.now(UTC),
            search_text="clinic project meeting",
        )
        db.add(note)
        db.commit()

        # 2. Export backup
        res_exp = client.post(
            "/api/v1/backup/export",
            headers={"Authorization": "Bearer t"},
            json={"password": BACKUP_PASS},
        )
        assert res_exp.status_code == 200
        assert "Content-Disposition" in res_exp.headers
        backup_bytes = res_exp.content
        assert len(backup_bytes) > 37
        assert backup_bytes[:4] == b"PGB1"

        # 3. Wipe synced tables completely (replace test)
        db.query(NoteMention).delete()
        db.query(Note).delete()
        db.query(Relationship).delete()
        db.query(Institution).delete()
        db.query(Person).delete()
        db.commit()

        assert db.query(Person).count() == 0
        assert db.query(Note).count() == 0
        db.commit()

        # 4. Restore backup in replace mode
        restore_file = io.BytesIO(backup_bytes)
        res_res = client.post(
            "/api/v1/backup/restore",
            headers={"Authorization": "Bearer t"},
            files={"file": ("backup.pgb", restore_file, "application/octet-stream")},
            data={
                "password": BACKUP_PASS,
                "owner_password": TEST_OWNER_PASS,
                "mode": "replace",
            },
        )
        assert res_res.status_code == 200, res_res.text
        res_data = res_res.json()
        assert res_data["status"] == "success"
        assert res_data["mode"] == "replace"
        assert res_data["rows_restored"] >= 4

        # 5. Verify row-level equality in database
        restored_p1 = db.query(Person).filter(Person.id == p1.id).first()
        assert restored_p1 is not None
        assert restored_p1.full_name == "Mahmudul Hasan"
        assert restored_p1.phones == ["01711223344"]
        assert restored_p1.is_self is True
        assert "mahmudul" in restored_p1.search_text.lower()

        restored_p2 = db.query(Person).filter(Person.id == p2.id).first()
        assert restored_p2 is not None
        assert restored_p2.full_name == "Farhana Ahmed"

        restored_rel = db.query(Relationship).filter(Relationship.id == rel.id).first()
        assert restored_rel is not None
        assert restored_rel.strength == 4

        restored_note = db.query(Note).filter(Note.id == note.id).first()
        assert restored_note is not None
        assert restored_note.amount == 25000.0
        assert restored_note.priority == "urgent"
        assert restored_note.rank_ts is not None

        # Check mention rebuild
        mention = db.query(NoteMention).filter(NoteMention.note_id == note.id).first()
        assert mention is not None
        assert mention.person_id == p2.id

    finally:
        db.close()


def test_backup_restore_merge_lww():
    """Verify restore in 'merge' mode respects Last-Write-Wins (LWW)."""
    db = SessionLocal()
    try:
        t0 = datetime(2026, 1, 1, 12, 0, 0, tzinfo=UTC)
        t_newer = datetime(2026, 1, 10, 12, 0, 0, tzinfo=UTC)

        p = Person(
            id=uuid.uuid4(),
            full_name="Original Name",
            phones=["01700000000"],
            updated_at=t0,
            search_text="original name",
        )
        db.add(p)
        db.commit()

        # Export with t0
        res_exp = client.post(
            "/api/v1/backup/export",
            headers={"Authorization": "Bearer t"},
            json={"password": BACKUP_PASS},
        )
        backup_bytes = res_exp.content

        # Case 1: Database has newer updated_at (server wins)
        p.full_name = "Newer DB Name"
        p.updated_at = t_newer
        db.commit()

        restore_file = io.BytesIO(backup_bytes)
        res = client.post(
            "/api/v1/backup/restore",
            headers={"Authorization": "Bearer t"},
            files={"file": ("backup.pgb", restore_file, "application/octet-stream")},
            data={
                "password": BACKUP_PASS,
                "owner_password": TEST_OWNER_PASS,
                "mode": "merge",
            },
        )
        assert res.status_code == 200

        db.refresh(p)
        assert p.full_name == "Newer DB Name", "Server should win when existing updated_at is newer"

    finally:
        db.close()


def test_backup_tamper_rejection():
    """Verify flipping any byte in the ciphertext stream causes immediate rejection."""
    db = SessionLocal()
    try:
        p = Person(id=uuid.uuid4(), full_name="Tamper Test", search_text="tamper")
        db.add(p)
        db.commit()

        res_exp = client.post(
            "/api/v1/backup/export",
            headers={"Authorization": "Bearer t"},
            json={"password": BACKUP_PASS},
        )
        backup_bytes = bytearray(res_exp.content)

        # Flip a byte in the encrypted chunk
        tamper_idx = min(60, len(backup_bytes) - 5)
        backup_bytes[tamper_idx] ^= 0xFF

        restore_file = io.BytesIO(bytes(backup_bytes))
        res = client.post(
            "/api/v1/backup/restore",
            headers={"Authorization": "Bearer t"},
            files={"file": ("backup.pgb", restore_file, "application/octet-stream")},
            data={
                "password": BACKUP_PASS,
                "owner_password": TEST_OWNER_PASS,
                "mode": "replace",
            },
        )
        assert res.status_code == 400
        assert "bad_backup" in res.text

    finally:
        db.close()


def test_backup_wrong_password_rejection():
    """Verify wrong decryption password causes immediate rejection."""
    db = SessionLocal()
    try:
        p = Person(id=uuid.uuid4(), full_name="Password Test", search_text="password")
        db.add(p)
        db.commit()

        res_exp = client.post(
            "/api/v1/backup/export",
            headers={"Authorization": "Bearer t"},
            json={"password": BACKUP_PASS},
        )
        backup_bytes = res_exp.content

        restore_file = io.BytesIO(backup_bytes)
        res = client.post(
            "/api/v1/backup/restore",
            headers={"Authorization": "Bearer t"},
            files={"file": ("backup.pgb", restore_file, "application/octet-stream")},
            data={
                "password": "WrongPassword123!",
                "owner_password": TEST_OWNER_PASS,
                "mode": "replace",
            },
        )
        assert res.status_code == 400
        assert "bad_backup" in res.text

    finally:
        db.close()


def test_backup_wrong_owner_password_rejection():
    """Verify wrong owner password confirmation causes 401 unauthenticated."""
    db = SessionLocal()
    try:
        p = Person(id=uuid.uuid4(), full_name="Auth Test", search_text="auth")
        db.add(p)
        db.commit()

        res_exp = client.post(
            "/api/v1/backup/export",
            headers={"Authorization": "Bearer t"},
            json={"password": BACKUP_PASS},
        )
        backup_bytes = res_exp.content

        restore_file = io.BytesIO(backup_bytes)
        res = client.post(
            "/api/v1/backup/restore",
            headers={"Authorization": "Bearer t"},
            files={"file": ("backup.pgb", restore_file, "application/octet-stream")},
            data={
                "password": BACKUP_PASS,
                "owner_password": "IncorrectOwnerPassword123",
                "mode": "replace",
            },
        )
        assert res.status_code == 401
        assert "invalid_owner_password" in res.text

    finally:
        db.close()

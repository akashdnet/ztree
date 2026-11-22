"""Encrypted Backup & Restore service (§14.2, T13.1).

Format:
- Header (33 bytes):
  - Magic "PGB1" (4 bytes)
  - Version u8 (1 byte, 1)
  - Salt (16 bytes)
  - KDF params: time (4 bytes big-endian), memory_kb (4 bytes big-endian), parallelism (4 bytes big-endian)
- Chunks:
  - Chunk length u32 (4 bytes big-endian)
  - AES-256-GCM ciphertext with 16-byte authentication tag
  - Nonce: 12-byte big-endian counter (chunk_index)
  - Plaintext: gzip'd JSON Lines
- Terminal chunk:
  - 4 zero bytes (0x00000000)
"""

from collections.abc import Generator
from datetime import UTC, date, datetime
from decimal import Decimal
import json
import os
from typing import Any
import uuid
import zlib

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.argon2 import Argon2id
from sqlalchemy import (
    ARRAY,
    BigInteger,
    Boolean,
    Date,
    DateTime,
    Integer,
    Numeric,
    SmallInteger,
    text,
)
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Session

from app.core.constants import (
    BACKUP_ARGON2_MEMORY_KB,
    BACKUP_ARGON2_PARALLELISM,
    BACKUP_ARGON2_TIME,
    BACKUP_CHUNK_SIZE_BYTES,
    BACKUP_MAGIC,
    BACKUP_PASSWORD_MIN_LENGTH,
    BACKUP_VERSION,
)
from app.core.errors import AuthenticationError, BadRequestError
from app.core.security import verify_password
from app.graph.store import get_graph_store
from app.models.group import FamilyGroup, GroupLink, GroupMember
from app.models.institution import Institution, PersonInstitution
from app.models.note import Note
from app.models.person import Person
from app.models.relationship import Relationship
from app.models.suggestion import SuggestionDismissal
from app.models.user import User
from app.services.groups import build_group_search_text
from app.services.institutions import build_institution_search_text
from app.services.notes import compute_rank_ts, rebuild_note_mentions
from app.services.persons import build_search_text
from app.services.relationships import build_relationship_search_text
from app.utils.bn_text import search_key
from app.utils.mentions import to_plain

# Synced models in dependency order
SYNCED_TABLES = [
    ("persons", Person),
    ("institutions", Institution),
    ("family_groups", FamilyGroup),
    ("relationships", Relationship),
    ("person_institutions", PersonInstitution),
    ("group_members", GroupMember),
    ("group_links", GroupLink),
    ("notes", Note),
    ("suggestion_dismissals", SuggestionDismissal),
]


def serialize_row(inst: Any, exclude_cols: tuple[str, ...] = ()) -> dict[str, Any]:
    """Serialize a SQLAlchemy model instance to a JSON-compatible dict."""
    out: dict[str, Any] = {}
    for c in inst.__table__.columns:
        if c.name in exclude_cols:
            continue
        v = getattr(inst, c.name)
        if v is None:
            out[c.name] = None
        elif isinstance(v, uuid.UUID):
            out[c.name] = str(v)
        elif isinstance(v, (datetime, date)):
            out[c.name] = v.isoformat()
        elif isinstance(v, Decimal):
            out[c.name] = float(v)
        else:
            out[c.name] = v
    return out


def deserialize_val(col: Any, val: Any) -> Any:
    """Deserialize a JSON value back into the column's native Python type."""
    if val is None:
        return None
    col_type = col.type
    if isinstance(col_type, PG_UUID):
        return uuid.UUID(val) if isinstance(val, str) else val
    elif isinstance(col_type, DateTime):
        return datetime.fromisoformat(val) if isinstance(val, str) else val
    elif isinstance(col_type, Date):
        return date.fromisoformat(val) if isinstance(val, str) else val
    elif isinstance(col_type, Numeric):
        return Decimal(str(val))
    elif isinstance(col_type, Boolean):
        return bool(val)
    elif isinstance(col_type, (Integer, SmallInteger, BigInteger)):
        return int(val)
    elif isinstance(col_type, ARRAY):
        return list(val)
    return val


def export_backup_stream(
    password: str,
    db: Session,
) -> Generator[bytes, None, None]:
    """Stream an encrypted backup archive (.pgb) using Argon2id and AES-256-GCM (§14.2)."""
    if len(password) < BACKUP_PASSWORD_MIN_LENGTH:
        raise BadRequestError(
            f"Password must be at least {BACKUP_PASSWORD_MIN_LENGTH} characters",
            code="weak_password",
        )

    # 1. KDF & AES-GCM
    salt = os.urandom(16)
    kdf = Argon2id(
        salt=salt,
        length=32,
        iterations=BACKUP_ARGON2_TIME,
        lanes=BACKUP_ARGON2_PARALLELISM,
        memory_cost=BACKUP_ARGON2_MEMORY_KB,
    )
    key = kdf.derive(password.encode("utf-8"))
    aesgcm = AESGCM(key)

    # 2. Write Header (33 bytes)
    header = (
        BACKUP_MAGIC
        + BACKUP_VERSION.to_bytes(1, "big")
        + salt
        + BACKUP_ARGON2_TIME.to_bytes(4, "big")
        + BACKUP_ARGON2_MEMORY_KB.to_bytes(4, "big")
        + BACKUP_ARGON2_PARALLELISM.to_bytes(4, "big")
    )
    yield header

    # 3. Setup streaming gzip compressor
    # wbits=31 generates standard gzip header and trailer
    compressor = zlib.compressobj(level=6, wbits=31)
    chunk_buffer = bytearray()
    chunk_index = 0

    def process_data(data_bytes: bytes) -> Generator[bytes, None, None]:
        nonlocal chunk_buffer, chunk_index
        compressed = compressor.compress(data_bytes)
        if compressed:
            chunk_buffer.extend(compressed)

        while len(chunk_buffer) >= BACKUP_CHUNK_SIZE_BYTES:
            slice_bytes = bytes(chunk_buffer[:BACKUP_CHUNK_SIZE_BYTES])
            del chunk_buffer[:BACKUP_CHUNK_SIZE_BYTES]

            nonce = chunk_index.to_bytes(12, "big")
            ciphertext = aesgcm.encrypt(nonce, slice_bytes, None)
            yield len(ciphertext).to_bytes(4, "big") + ciphertext
            chunk_index += 1

    # 4. Stream Metadata Header
    now = datetime.now(UTC)
    photo_keys: list[str] = [
        r[0] for r in db.query(Person.photo_key).filter(Person.photo_key.is_not(None)).all() if r[0]
    ]
    meta_line = (
        json.dumps({
            "type": "meta",
            "version": BACKUP_VERSION,
            "exported_at": now.isoformat(),
            "locations_version": "1.0",
            "relation_types_version": "1.0",
            "photo_keys": photo_keys,
        })
        + "\n"
    )
    yield from process_data(meta_line.encode("utf-8"))

    # 5. Stream Synced Tables in Dependency Order
    for table_name, model_cls in SYNCED_TABLES:
        exclude_cols: tuple[str, ...] = ()
        if model_cls is Person:
            exclude_cols = ("search_text",)
        elif model_cls is Note:
            exclude_cols = ("rank_ts", "search_text")
        elif model_cls is Relationship:
            exclude_cols = ("search_text",)
        elif model_cls is FamilyGroup:
            exclude_cols = ("search_text",)
        elif model_cls is Institution:
            exclude_cols = ("search_text",)

        # Query all rows including soft-deleted
        query = db.query(model_cls).order_by(model_cls.id)
        # Process in batches to keep memory usage strictly bounded
        batch_size = 500
        offset = 0
        while True:
            rows = query.offset(offset).limit(batch_size).all()
            if not rows:
                break
            for row in rows:
                row_dict = serialize_row(row, exclude_cols=exclude_cols)
                line = json.dumps({"type": "row", "table": table_name, "data": row_dict}) + "\n"
                yield from process_data(line.encode("utf-8"))
            offset += len(rows)

    # 6. Flush Compressor and Emit Remaining Chunks
    tail = compressor.flush()
    if tail:
        chunk_buffer.extend(tail)

    while len(chunk_buffer) > 0:
        slice_bytes = bytes(chunk_buffer[:BACKUP_CHUNK_SIZE_BYTES])
        del chunk_buffer[:BACKUP_CHUNK_SIZE_BYTES]

        nonce = chunk_index.to_bytes(12, "big")
        ciphertext = aesgcm.encrypt(nonce, slice_bytes, None)
        yield len(ciphertext).to_bytes(4, "big") + ciphertext
        chunk_index += 1

    # 7. Terminal EOF marker (4 zero bytes)
    yield (0).to_bytes(4, "big")


def restore_backup(
    file_bytes: bytes,
    password: str,
    owner_password: str,
    mode: str,
    current_user: User,
    db: Session,
) -> dict[str, Any]:
    """Restore an encrypted backup archive (.pgb) in a single atomic transaction (§14.2)."""
    # 1. Verify owner's account password
    if not verify_password(owner_password, current_user.password_hash):
        raise AuthenticationError("Invalid owner confirmation password", code="invalid_owner_password")

    if mode not in ("replace", "merge"):
        raise BadRequestError("Mode must be 'replace' or 'merge'", code="invalid_mode")

    # 2. Parse & Verify Header
    if len(file_bytes) < 37:
        raise BadRequestError("Backup file is too small or corrupted", code="bad_backup")

    magic = file_bytes[:4]
    if magic != BACKUP_MAGIC:
        raise BadRequestError("Invalid backup file magic", code="bad_backup")

    version = file_bytes[4]
    if version != BACKUP_VERSION:
        raise BadRequestError(f"Unsupported backup version {version}", code="bad_backup")

    salt = file_bytes[5:21]
    time_cost = int.from_bytes(file_bytes[21:25], "big")
    memory_cost = int.from_bytes(file_bytes[25:29], "big")
    parallelism = int.from_bytes(file_bytes[29:33], "big")

    # 3. KDF derivation
    try:
        kdf = Argon2id(
            salt=salt,
            length=32,
            iterations=time_cost,
            lanes=parallelism,
            memory_cost=memory_cost,
        )
        key = kdf.derive(password.encode("utf-8"))
        aesgcm = AESGCM(key)
    except Exception as e:
        raise BadRequestError("Failed to derive encryption key", code="bad_backup") from e

    # 4. Decrypt & Decompress Chunks
    offset = 33
    chunk_index = 0
    decompressor = zlib.decompressobj(wbits=31)
    decompressed_bytes = bytearray()

    while offset < len(file_bytes):
        if offset + 4 > len(file_bytes):
            raise BadRequestError("Incomplete chunk header", code="bad_backup")
        chunk_len = int.from_bytes(file_bytes[offset : offset + 4], "big")
        offset += 4

        if chunk_len == 0:
            # EOF marker reached
            break

        if offset + chunk_len > len(file_bytes):
            raise BadRequestError("Incomplete chunk data in backup file", code="bad_backup")

        ciphertext = file_bytes[offset : offset + chunk_len]
        offset += chunk_len

        nonce = chunk_index.to_bytes(12, "big")
        try:
            plaintext = aesgcm.decrypt(nonce, ciphertext, None)
        except InvalidTag as it_err:
            raise BadRequestError("Corrupted backup or wrong password", code="bad_backup") from it_err
        except Exception as err:
            raise BadRequestError("Decryption error", code="bad_backup") from err

        decompressed_bytes.extend(decompressor.decompress(plaintext))
        chunk_index += 1

    try:
        decompressed_bytes.extend(decompressor.flush())
    except Exception as e:
        raise BadRequestError("Corrupted gzip data stream", code="bad_backup") from e

    # 5. Parse JSON Lines into Table Rows
    lines = decompressed_bytes.decode("utf-8").splitlines()
    if not lines:
        raise BadRequestError("Empty backup data", code="bad_backup")

    rows_by_table: dict[str, list[dict[str, Any]]] = {}
    for line in lines:
        if not line.strip():
            continue
        obj = json.loads(line)
        if obj.get("type") == "row":
            t_name = obj["table"]
            rows_by_table.setdefault(t_name, []).append(obj["data"])

    # 6. Execute Restore in Atomic Database Transaction
    table_model_map = {name: model for name, model in SYNCED_TABLES}
    table_counts: dict[str, int] = {}
    total_restored = 0

    try:
        if mode == "replace":
            # Delete in reverse dependency order without requiring ACCESS EXCLUSIVE lock
            db.execute(
                text(
                    "DELETE FROM suggestion_dismissals; "
                    "DELETE FROM note_mentions; "
                    "DELETE FROM notes; "
                    "DELETE FROM group_links; "
                    "DELETE FROM group_members; "
                    "DELETE FROM person_institutions; "
                    "DELETE FROM relationship_history; "
                    "DELETE FROM relationships; "
                    "DELETE FROM family_groups; "
                    "DELETE FROM institutions; "
                    "DELETE FROM dossier_cache; "
                    "DELETE FROM persons;"
                )
            )
            # Reset sync sequence
            db.execute(text("SELECT setval('sync_seq_global', 1, false);"))

            # Insert rows in dependency order
            for table_name, model_cls in SYNCED_TABLES:
                raw_rows = rows_by_table.get(table_name, [])
                for r_data in raw_rows:
                    parsed = {
                        c.name: deserialize_val(c, r_data[c.name])
                        for c in model_cls.__table__.columns
                        if c.name in r_data and c.name != "sync_seq"
                    }
                    if model_cls is Note:
                        created_at = parsed.get("created_at") or datetime.now(UTC)
                        priority = parsed.get("priority", "normal")
                        is_resolved = parsed.get("is_resolved", False)
                        parsed["rank_ts"] = compute_rank_ts(created_at, priority, is_resolved)
                        if "search_text" not in parsed:
                            parsed["search_text"] = search_key(to_plain(parsed.get("body", "")))
                    elif model_cls is Person:
                        if "search_text" not in parsed:
                            parsed["search_text"] = ""
                    elif model_cls in (Relationship, FamilyGroup, Institution):
                        if "search_text" not in parsed:
                            parsed["search_text"] = ""

                    instance = model_cls(**parsed)
                    db.add(instance)
                db.flush()
                table_counts[table_name] = len(raw_rows)
                total_restored += len(raw_rows)

        elif mode == "merge":
            # Last-Write-Wins (LWW) upsert
            for table_name, model_cls in SYNCED_TABLES:
                raw_rows = rows_by_table.get(table_name, [])
                count = 0
                for r_data in raw_rows:
                    row_id = uuid.UUID(r_data["id"]) if isinstance(r_data["id"], str) else r_data["id"]
                    incoming_updated_at = (
                        datetime.fromisoformat(r_data["updated_at"])
                        if isinstance(r_data.get("updated_at"), str)
                        else r_data.get("updated_at")
                    )

                    existing = db.query(model_cls).filter(model_cls.id == row_id).first()
                    if existing:
                        # Apply only if incoming is strictly newer
                        if incoming_updated_at and existing.updated_at and incoming_updated_at > existing.updated_at:
                            for c in model_cls.__table__.columns:
                                if c.name in r_data and c.name not in ("id", "sync_seq"):
                                    setattr(existing, c.name, deserialize_val(c, r_data[c.name]))
                            count += 1
                    else:
                        parsed = {
                            c.name: deserialize_val(c, r_data[c.name])
                            for c in model_cls.__table__.columns
                            if c.name in r_data and c.name != "sync_seq"
                        }
                        if model_cls is Note:
                            created_at = parsed.get("created_at") or datetime.now(UTC)
                            priority = parsed.get("priority", "normal")
                            is_resolved = parsed.get("is_resolved", False)
                            parsed["rank_ts"] = compute_rank_ts(created_at, priority, is_resolved)
                            if "search_text" not in parsed:
                                parsed["search_text"] = search_key(to_plain(parsed.get("body", "")))
                        elif model_cls is Person:
                            if "search_text" not in parsed:
                                parsed["search_text"] = ""
                        elif model_cls in (Relationship, FamilyGroup, Institution):
                            if "search_text" not in parsed:
                                parsed["search_text"] = ""

                        instance = model_cls(**parsed)
                        db.add(instance)
                        count += 1
                db.flush()
                table_counts[table_name] = count
                total_restored += count

        # 7. Rebuild Derived Fields for All Tables
        # Persons search_text
        persons = db.query(Person).all()
        for p in persons:
            p.search_text = build_search_text(
                full_name=p.full_name,
                surname=p.surname,
                nickname=p.nickname,
                occupation=p.occupation,
                address_detail=p.address_detail,
                para_village=p.para_village,
                division_name=p.division_name,
                district_name=p.district_name,
                upazila_name=p.upazila_name,
            )

        # Institutions search_text
        institutions = db.query(Institution).all()
        for inst in institutions:
            inst.search_text = build_institution_search_text(
                name=inst.name,
                name_en=inst.name_en,
                type_=inst.type,
                address_detail=inst.address_detail,
                para_village=inst.para_village,
                note=inst.note,
                division_name=inst.division_name,
                district_name=inst.district_name,
                upazila_name=inst.upazila_name,
            )

        # FamilyGroups search_text
        groups = db.query(FamilyGroup).all()
        for g in groups:
            g.search_text = build_group_search_text(
                name=g.name,
                para_village=g.para_village,
                note=g.note,
            )

        # Relationships search_text
        relationships = db.query(Relationship).all()
        for rel in relationships:
            rel.search_text = build_relationship_search_text(
                custom_label=rel.custom_label,
                note=rel.note,
            )

        # Notes rank_ts, search_text, and mentions
        notes = db.query(Note).all()
        for n in notes:
            n.rank_ts = compute_rank_ts(n.created_at, n.priority, n.is_resolved)
            n.search_text = search_key(to_plain(n.body))
            rebuild_note_mentions(note_id=n.id, body=n.body, db=db)

        # Invalidate graph store cache
        store = get_graph_store()
        store._version = -1
        store._last_check = 0.0

        db.commit()

    except Exception:
        db.rollback()
        raise

    return {
        "status": "success",
        "mode": mode,
        "rows_restored": total_restored,
        "tables": table_counts,
        "restored_at": datetime.now(UTC).isoformat(),
    }

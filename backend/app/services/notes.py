import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import Integer, and_, case, cast, or_
from sqlalchemy.orm import Session

from app.core.constants import BOOST_HOURS
from app.core.errors import BadRequestError, NotFoundError, ValidationError
from app.core.pagination import decode_cursor, encode_cursor
from app.models.group import FamilyGroup
from app.models.institution import Institution
from app.models.note import Note, NoteMention
from app.models.person import Person
from app.schemas.note import NoteCreate, NoteMentionItem, NoteResponse, NoteUpdate
from app.services.media import StorageBackend, get_person_photo_urls, get_storage_backend
from app.utils.bn_text import search_key
from app.utils.mentions import extract_mentions, to_plain
from app.utils.uuid7 import uuid7


def compute_rank_ts(created_at: datetime, priority: str, is_resolved: bool) -> datetime:
    """Compute time-boosted rank_ts (§8.5).

    - If resolved: created_at (no boost)
    - If unresolved: created_at + boost_hours[priority]
    """
    if is_resolved:
        return created_at
    hours = BOOST_HOURS.get(priority, 0)
    return created_at + timedelta(hours=hours)


def serialize_note(
    note: Note,
    db: Session,
    storage: StorageBackend | None = None,
) -> NoteResponse:
    """Serialize Note entity to NoteResponse with target summary and mentions (§8.4)."""
    storage = storage or get_storage_backend()

    target_type = "person"
    target_name = None

    if note.person_id:
        target_type = "person"
        p = db.query(Person).filter(Person.id == note.person_id).first()
        target_name = p.full_name if p else None
    elif note.institution_id:
        target_type = "institution"
        inst = db.query(Institution).filter(Institution.id == note.institution_id).first()
        target_name = inst.name if inst else None
    elif note.group_id:
        target_type = "group"
        grp = db.query(FamilyGroup).filter(FamilyGroup.id == note.group_id).first()
        target_name = grp.name if grp else None

    # Resolve mentions
    mentions_records = db.query(NoteMention).filter(NoteMention.note_id == note.id).all()
    mentioned_ids = [m.person_id for m in mentions_records]
    mentions_items = []
    if mentioned_ids:
        persons = (
            db.query(Person).filter(Person.id.in_(mentioned_ids), Person.deleted_at.is_(None)).all()
        )
        for person in persons:
            _, thumb_url = get_person_photo_urls(person, storage)
            mentions_items.append(
                NoteMentionItem(
                    person_id=person.id,
                    full_name=person.full_name,
                    photo_thumb_url=thumb_url,
                )
            )

    return NoteResponse(
        id=note.id,
        person_id=note.person_id,
        institution_id=note.institution_id,
        group_id=note.group_id,
        target_type=target_type,
        target_name=target_name,
        body=note.body,
        priority=note.priority,
        category=note.category,
        is_pinned=note.is_pinned,
        is_resolved=note.is_resolved,
        resolved_at=note.resolved_at,
        sentiment=note.sentiment,
        due_date=note.due_date,
        amount=note.amount,
        money_direction=note.money_direction,
        rank_ts=note.rank_ts,
        search_text=note.search_text,
        created_at=note.created_at,
        updated_at=note.updated_at,
        sync_seq=note.sync_seq,
        mentions=mentions_items,
    )


def rebuild_note_mentions(note_id: uuid.UUID, body: str, db: Session) -> list[NoteMention]:
    """Rebuild note_mentions from body tokens (§8.4).

    Ignores deleted or non-existent persons.
    """
    db.query(NoteMention).filter(NoteMention.note_id == note_id).delete()
    db.flush()

    person_ids = extract_mentions(body)
    if not person_ids:
        return []

    valid_persons = (
        db.query(Person.id).filter(Person.id.in_(person_ids), Person.deleted_at.is_(None)).all()
    )
    valid_ids = {p[0] for p in valid_persons}

    mentions = []
    for pid in person_ids:
        if pid in valid_ids:
            nm = NoteMention(note_id=note_id, person_id=pid)
            db.add(nm)
            mentions.append(nm)

    db.flush()
    return mentions


def validate_note_target(
    person_id: uuid.UUID | None,
    institution_id: uuid.UUID | None,
    group_id: uuid.UUID | None,
    db: Session,
) -> None:
    """Validate that note targets exactly one existing, non-deleted entity (§8.4)."""
    targets = [person_id, institution_id, group_id]
    non_null_count = sum(1 for t in targets if t is not None)
    if non_null_count != 1:
        raise ValidationError(
            "Note must target exactly one of person_id, institution_id, or group_id",
            code="invalid_target",
        )

    if person_id is not None:
        p = db.query(Person).filter(Person.id == person_id, Person.deleted_at.is_(None)).first()
        if not p:
            raise NotFoundError(
                f"Target person {person_id} not found", code="target_person_not_found"
            )
    elif institution_id is not None:
        inst = (
            db.query(Institution)
            .filter(Institution.id == institution_id, Institution.deleted_at.is_(None))
            .first()
        )
        if not inst:
            raise NotFoundError(
                f"Target institution {institution_id} not found",
                code="target_institution_not_found",
            )
    elif group_id is not None:
        grp = (
            db.query(FamilyGroup)
            .filter(FamilyGroup.id == group_id, FamilyGroup.deleted_at.is_(None))
            .first()
        )
        if not grp:
            raise NotFoundError(f"Target group {group_id} not found", code="target_group_not_found")


def create_note(data: NoteCreate, db: Session) -> Note:
    """Create a new note with target validation, money rules, rank_ts, and mentions (§8.4, §8.5)."""
    validate_note_target(data.person_id, data.institution_id, data.group_id, db)

    # Money note validation (§8.4)
    amount = data.amount
    money_direction = data.money_direction
    category = data.category

    if amount is not None:
        if not money_direction:
            raise ValidationError(
                "money_direction ('receivable' or 'payable') is required when amount is set",
                code="missing_money_direction",
            )
        if category == "general":
            category = "money"

    now = datetime.now(UTC)
    rank_ts = compute_rank_ts(now, data.priority, False)
    st = search_key(to_plain(data.body))

    note = Note(
        id=uuid7(),
        person_id=data.person_id,
        institution_id=data.institution_id,
        group_id=data.group_id,
        body=data.body.strip(),
        priority=data.priority,
        category=category,
        is_pinned=data.is_pinned,
        is_resolved=False,
        resolved_at=None,
        sentiment=data.sentiment,
        due_date=data.due_date,
        amount=amount,
        money_direction=money_direction,
        rank_ts=rank_ts,
        search_text=st,
        created_at=now,
        updated_at=now,
    )
    db.add(note)
    db.flush()

    rebuild_note_mentions(note.id, note.body, db)

    db.commit()
    db.refresh(note)
    return note


def get_note_by_id(note_id: uuid.UUID, db: Session, include_deleted: bool = False) -> Note:
    """Retrieve note by ID."""
    query = db.query(Note).filter(Note.id == note_id)
    if not include_deleted:
        query = query.filter(Note.deleted_at.is_(None))
    note = query.first()
    if not note:
        raise NotFoundError(f"Note {note_id} not found", code="note_not_found")
    return note


def update_note(note_id: uuid.UUID, data: NoteUpdate, db: Session) -> Note:
    """Update note fields with rank_ts recomputation and mentions rebuild (§8.4, §8.5)."""
    note = get_note_by_id(note_id, db)

    if data.body is not None:
        note.body = data.body.strip()
        note.search_text = search_key(to_plain(note.body))
        rebuild_note_mentions(note.id, note.body, db)

    if data.priority is not None:
        note.priority = data.priority

    if data.category is not None:
        note.category = data.category

    if data.due_date is not None:
        note.due_date = data.due_date

    if data.sentiment is not None:
        note.sentiment = data.sentiment

    if data.is_pinned is not None:
        note.is_pinned = data.is_pinned

    # Money rules
    if data.amount is not None or data.money_direction is not None:
        new_amount = data.amount if data.amount is not None else note.amount
        new_dir = data.money_direction if data.money_direction is not None else note.money_direction
        if new_amount is not None and not new_dir:
            raise ValidationError(
                "money_direction ('receivable' or 'payable') is required when amount is set",
                code="missing_money_direction",
            )
        if new_amount is not None and note.category == "general":
            note.category = "money"
        note.amount = new_amount
        note.money_direction = new_dir

    # Recompute rank_ts
    note.rank_ts = compute_rank_ts(note.created_at, note.priority, note.is_resolved)
    note.updated_at = datetime.now(UTC)

    db.commit()
    db.refresh(note)
    return note


def resolve_note(note_id: uuid.UUID, is_resolved: bool, db: Session) -> Note:
    """Set note resolution status and update rank_ts (§8.4, §8.5)."""
    note = get_note_by_id(note_id, db)
    note.is_resolved = is_resolved
    note.resolved_at = datetime.now(UTC) if is_resolved else None
    note.rank_ts = compute_rank_ts(note.created_at, note.priority, is_resolved)
    note.updated_at = datetime.now(UTC)

    db.commit()
    db.refresh(note)
    return note


def pin_note(note_id: uuid.UUID, is_pinned: bool, db: Session) -> Note:
    """Toggle or set note pinned status (§8.4)."""
    note = get_note_by_id(note_id, db)
    note.is_pinned = is_pinned
    note.updated_at = datetime.now(UTC)

    db.commit()
    db.refresh(note)
    return note


def soft_delete_note(note_id: uuid.UUID, db: Session) -> None:
    """Soft delete note."""
    note = get_note_by_id(note_id, db)
    now = datetime.now(UTC)
    note.deleted_at = now
    note.updated_at = now
    db.commit()


def restore_note(note_id: uuid.UUID, db: Session) -> Note:
    """Restore soft-deleted note."""
    note = get_note_by_id(note_id, db, include_deleted=True)
    note.deleted_at = None
    note.updated_at = datetime.now(UTC)
    db.commit()
    db.refresh(note)
    return note


def get_person_notes(
    person_id: uuid.UUID,
    db: Session,
    cursor: str | None = None,
    limit: int = 20,
    storage: StorageBackend | None = None,
) -> tuple[list[NoteResponse], str | None]:
    """Retrieve profile notes for a person with custom priority-pinned ordering and keyset cursor (§8.5).

    Order:
    1. is_pinned DESC
    2. unresolved Urgent (0) / Important (1) / others (2)
    3. created_at DESC
    4. id DESC
    """
    p = db.query(Person).filter(Person.id == person_id, Person.deleted_at.is_(None)).first()
    if not p:
        raise NotFoundError(f"Person {person_id} not found", code="person_not_found")

    priority_rank = case(
        (and_(~Note.is_resolved, Note.priority == "urgent"), 0),
        (and_(~Note.is_resolved, Note.priority == "important"), 1),
        else_=2,
    )

    query = db.query(Note).filter(
        Note.person_id == person_id,
        Note.deleted_at.is_(None),
    )

    if cursor:
        try:
            cursor_k, cursor_id = decode_cursor(cursor)
            cursor_uuid = uuid.UUID(cursor_id)
            parts = cursor_k.split("|")
            pin_col = cast(Note.is_pinned, Integer)
            if len(parts) == 3:
                c_pin_int = 1 if int(parts[0]) == 1 else 0
                c_prio = int(parts[1])
                c_dt = datetime.fromisoformat(parts[2])
                query = query.filter(
                    or_(
                        pin_col < c_pin_int,
                        and_(
                            pin_col == c_pin_int,
                            or_(
                                priority_rank > c_prio,
                                and_(
                                    priority_rank == c_prio,
                                    or_(
                                        Note.created_at < c_dt,
                                        and_(Note.created_at == c_dt, Note.id < cursor_uuid),
                                    ),
                                ),
                            ),
                        ),
                    )
                )
            else:
                c_dt = datetime.fromisoformat(cursor_k)
                query = query.filter(
                    or_(
                        Note.created_at < c_dt,
                        and_(Note.created_at == c_dt, Note.id < cursor_uuid),
                    )
                )
        except Exception as exc:
            raise BadRequestError(f"Invalid cursor: {exc}") from exc

    query = query.order_by(
        Note.is_pinned.desc(),
        priority_rank.asc(),
        Note.created_at.desc(),
        Note.id.desc(),
    )

    items = query.limit(limit + 1).all()

    has_more = len(items) > limit
    page_items = items[:limit]

    next_cursor = None
    if has_more and page_items:
        last = page_items[-1]
        last_prio = (
            0
            if (not last.is_resolved and last.priority == "urgent")
            else (1 if (not last.is_resolved and last.priority == "important") else 2)
        )
        next_cursor = encode_cursor(
            f"{1 if last.is_pinned else 0}|{last_prio}|{last.created_at.isoformat()}",
            str(last.id),
        )

    serialized = [serialize_note(item, db, storage) for item in page_items]
    return serialized, next_cursor

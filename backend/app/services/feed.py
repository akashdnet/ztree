import uuid
from datetime import datetime
from typing import Literal

from sqlalchemy import and_, or_
from sqlalchemy.orm import Session, joinedload

from app.core.constants import DEFAULT_PAGE_LIMIT, MAX_PAGE_LIMIT
from app.core.errors import BadRequestError
from app.core.pagination import decode_cursor, encode_cursor
from app.models.group import FamilyGroup
from app.models.institution import Institution
from app.models.note import Note, NoteMention
from app.models.person import Person
from app.schemas.feed import (
    FeedItemResponse,
    FeedResponse,
    FeedTab,
    MentionSummary,
    TargetSummary,
)
from app.services.media import StorageBackend, get_person_photo_urls, get_storage_backend
from app.utils.mentions import to_plain


def serialize_feed_item(
    note: Note,
    storage: StorageBackend | None = None,
) -> FeedItemResponse:
    """Format a Note model into a FeedItemResponse with target and mentions summaries (§8.5)."""
    storage = storage or get_storage_backend()

    # 1. Resolve target details
    if note.person_id is not None:
        target_type: Literal["person", "institution", "group"] = "person"
        target_id = note.person_id
        p = note.person
        target_name = p.full_name if p else ""
        p_url, p_thumb = get_person_photo_urls(p, storage) if p else (None, None)
        target_summary = TargetSummary(
            id=target_id,
            type="person",
            name=target_name,
            thumb_url=p_thumb,
            photo_url=p_url,
            occupation=p.occupation if p else None,
        )
        target_thumb_url = p_thumb
    elif note.institution_id is not None:
        target_type = "institution"
        target_id = note.institution_id
        inst = note.institution
        target_name = inst.name if inst else ""
        target_summary = TargetSummary(
            id=target_id,
            type="institution",
            name=target_name,
            institution_type=inst.type if inst else None,
        )
        target_thumb_url = None
    else:
        target_type = "group"
        target_id = note.group_id or uuid.UUID(int=0)
        grp = note.group
        target_name = grp.name if grp else ""
        target_summary = TargetSummary(
            id=target_id,
            type="group",
            name=target_name,
            group_kind=grp.kind if grp else None,
        )
        target_thumb_url = None

    # 2. Resolve mentions
    mentions: list[MentionSummary] = []
    if note.mentions:
        for nm in note.mentions:
            mp = nm.person
            m_name = mp.full_name if mp else ""
            _, m_thumb = get_person_photo_urls(mp, storage) if mp else (None, None)
            mentions.append(
                MentionSummary(
                    person_id=nm.person_id,
                    name=m_name,
                    thumb_url=m_thumb,
                )
            )

    # 3. Plaintext snippet (first 280 characters)
    plain = to_plain(note.body)
    snippet = plain[:280]

    return FeedItemResponse(
        id=note.id,
        target_type=target_type,
        target_id=target_id,
        target=target_summary,
        target_name=target_name,
        target_thumb_url=target_thumb_url,
        body=note.body,
        snippet=snippet,
        priority=note.priority,  # type: ignore[arg-type]
        category=note.category,  # type: ignore[arg-type]
        is_pinned=note.is_pinned,
        is_resolved=note.is_resolved,
        resolved_at=note.resolved_at,
        sentiment=note.sentiment,
        due_date=note.due_date,
        amount=note.amount,
        money_direction=note.money_direction,  # type: ignore[arg-type]
        mentions=mentions,
        rank_ts=note.rank_ts,
        created_at=note.created_at,
        updated_at=note.updated_at,
        sync_seq=note.sync_seq,
    )


def get_feed(
    tab: FeedTab = "smart",
    person_id: uuid.UUID | None = None,
    category: str | None = None,
    division_id: int | None = None,
    district_id: int | None = None,
    upazila_id: int | None = None,
    cursor: str | None = None,
    limit: int = DEFAULT_PAGE_LIMIT,
    db: Session = None,
) -> FeedResponse:
    """Retrieve feed with tabs, filters, and keyset cursor (§8.5)."""
    limit = max(1, min(limit, MAX_PAGE_LIMIT))

    query = (
        db.query(Note)
        .filter(Note.deleted_at.is_(None))
        .options(
            joinedload(Note.person),
            joinedload(Note.institution),
            joinedload(Note.group),
            joinedload(Note.mentions).joinedload(NoteMention.person),
        )
    )

    # 1. Tab filter
    if tab == "important":
        query = query.filter(
            Note.is_resolved.is_(False),
            Note.priority.in_(["important", "urgent"]),
        )

    # 2. Category filter
    if category:
        query = query.filter(Note.category == category)

    # 3. Person filter (target is person OR person is mentioned)
    if person_id is not None:
        query = query.filter(
            or_(
                Note.person_id == person_id,
                Note.id.in_(
                    db.query(NoteMention.note_id).filter(NoteMention.person_id == person_id)
                ),
            )
        )

    # 4. Location filter (via target's location)
    if any(loc is not None for loc in (division_id, district_id, upazila_id)):
        query = (
            query.outerjoin(Person, Note.person_id == Person.id)
            .outerjoin(Institution, Note.institution_id == Institution.id)
            .outerjoin(FamilyGroup, Note.group_id == FamilyGroup.id)
        )
        if upazila_id is not None:
            query = query.filter(
                or_(
                    Person.upazila_id == upazila_id,
                    Institution.upazila_id == upazila_id,
                    FamilyGroup.upazila_id == upazila_id,
                )
            )
        if district_id is not None:
            query = query.filter(
                or_(
                    Person.district_id == district_id,
                    Institution.district_id == district_id,
                    FamilyGroup.district_id == district_id,
                )
            )
        if division_id is not None:
            query = query.filter(
                or_(
                    Person.division_id == division_id,
                    Institution.division_id == division_id,
                    FamilyGroup.division_id == division_id,
                )
            )

    # 5. Keyset Cursor & Sorting
    if tab == "latest":
        if cursor:
            try:
                cursor_k, cursor_id = decode_cursor(cursor)
                cursor_dt = datetime.fromisoformat(cursor_k)
                cursor_uuid = uuid.UUID(cursor_id)
                query = query.filter(
                    or_(
                        Note.created_at < cursor_dt,
                        and_(
                            Note.created_at == cursor_dt,
                            Note.id < cursor_uuid,
                        ),
                    )
                )
            except Exception as exc:
                raise BadRequestError(f"Invalid cursor: {exc}") from exc
        query = query.order_by(Note.created_at.desc(), Note.id.desc())
    else:
        # 'smart' or 'important' ordered by (rank_ts DESC, id DESC)
        if cursor:
            try:
                cursor_k, cursor_id = decode_cursor(cursor)
                cursor_dt = datetime.fromisoformat(cursor_k)
                cursor_uuid = uuid.UUID(cursor_id)
                query = query.filter(
                    or_(
                        Note.rank_ts < cursor_dt,
                        and_(
                            Note.rank_ts == cursor_dt,
                            Note.id < cursor_uuid,
                        ),
                    )
                )
            except Exception as exc:
                raise BadRequestError(f"Invalid cursor: {exc}") from exc
        query = query.order_by(Note.rank_ts.desc(), Note.id.desc())

    # 6. Keyset pagination limit + 1
    items = query.limit(limit + 1).all()
    has_more = len(items) > limit
    page_items = items[:limit]

    next_cursor = None
    if has_more and page_items:
        last = page_items[-1]
        if tab == "latest":
            next_cursor = encode_cursor(last.created_at.isoformat(), str(last.id))
        else:
            next_cursor = encode_cursor(last.rank_ts.isoformat(), str(last.id))

    storage = get_storage_backend()
    feed_items = [serialize_feed_item(item, storage) for item in page_items]

    return FeedResponse(
        items=feed_items,
        next_cursor=next_cursor,
        tab=tab,
    )

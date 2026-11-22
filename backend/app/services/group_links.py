import uuid
from datetime import UTC, datetime

from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.core.errors import ConflictError, NotFoundError, ValidationError
from app.models.group import FamilyGroup, GroupLink
from app.schemas.group_link import (
    LINK_TYPE_LABELS,
    GroupLinkCreate,
    GroupLinkResponse,
    GroupLinkUpdate,
)
from app.utils.uuid7 import uuid7


def format_group_link(link: GroupLink) -> GroupLinkResponse:
    """Helper to format a GroupLink model into GroupLinkResponse with bilingual labels."""
    labels = LINK_TYPE_LABELS.get(
        link.link_type,
        {"bn": link.link_type, "en": link.link_type},
    )
    return GroupLinkResponse(
        id=link.id,
        from_group_id=link.from_group_id,
        to_group_id=link.to_group_id,
        link_type=link.link_type,
        label_bn=labels["bn"],
        label_en=labels["en"],
        note=link.note,
        from_group_name=link.from_group.name if link.from_group else None,
        to_group_name=link.to_group.name if link.to_group else None,
        created_at=link.created_at,
        updated_at=link.updated_at,
        sync_seq=link.sync_seq,
    )


def validate_group_link_parties(
    from_group_id: uuid.UUID,
    to_group_id: uuid.UUID,
    db: Session,
) -> tuple[FamilyGroup, FamilyGroup]:
    """Validate that from_group and to_group exist, are not deleted, and differ."""
    if from_group_id == to_group_id:
        raise ValidationError(
            "Source and target groups must be different",
            code="self_link_prohibited",
        )

    from_group = (
        db.query(FamilyGroup)
        .filter(
            FamilyGroup.id == from_group_id,
            FamilyGroup.deleted_at.is_(None),
        )
        .first()
    )
    if not from_group:
        raise NotFoundError(
            f"Source group with ID {from_group_id} not found",
            code="source_group_not_found",
        )

    to_group = (
        db.query(FamilyGroup)
        .filter(
            FamilyGroup.id == to_group_id,
            FamilyGroup.deleted_at.is_(None),
        )
        .first()
    )
    if not to_group:
        raise NotFoundError(
            f"Target group with ID {to_group_id} not found",
            code="target_group_not_found",
        )

    return from_group, to_group


def create_group_link(data: GroupLinkCreate, db: Session) -> GroupLink:
    """Create a new group link with validation and uniqueness checks."""
    # 1. Idempotency check if id is provided
    if data.id is not None:
        existing = db.query(GroupLink).filter(GroupLink.id == data.id).first()
        if existing:
            if (
                existing.deleted_at is None
                and existing.from_group_id == data.from_group_id
                and existing.to_group_id == data.to_group_id
            ):
                return existing
            raise ConflictError(f"Group link with ID {data.id} already exists with different data")

    # 2. Validate parties
    validate_group_link_parties(data.from_group_id, data.to_group_id, db)

    # 3. Check unique partial index on (from_group_id, to_group_id) WHERE deleted_at IS NULL
    conflict = (
        db.query(GroupLink)
        .filter(
            GroupLink.from_group_id == data.from_group_id,
            GroupLink.to_group_id == data.to_group_id,
            GroupLink.deleted_at.is_(None),
        )
        .first()
    )
    if conflict:
        raise ConflictError(
            "An active group link between these groups already exists",
            code="group_link_exists",
        )

    link = GroupLink(
        id=data.id or uuid7(),
        from_group_id=data.from_group_id,
        to_group_id=data.to_group_id,
        link_type=data.link_type,
        note=data.note.strip() if data.note else None,
    )

    db.add(link)
    db.commit()
    db.refresh(link)
    return link


def get_group_link_by_id(
    link_id: uuid.UUID,
    db: Session,
    include_deleted: bool = False,
) -> GroupLink:
    """Retrieve group link by ID."""
    query = db.query(GroupLink).filter(GroupLink.id == link_id)
    if not include_deleted:
        query = query.filter(GroupLink.deleted_at.is_(None))
    link = query.first()
    if not link:
        raise NotFoundError(f"Group link with ID {link_id} not found")
    return link


def list_group_links(
    from_group_id: uuid.UUID | None = None,
    to_group_id: uuid.UUID | None = None,
    group_id: uuid.UUID | None = None,
    link_type: str | None = None,
    db: Session = None,
) -> list[GroupLink]:
    """List group links with filters."""
    query = db.query(GroupLink).filter(GroupLink.deleted_at.is_(None))

    if from_group_id:
        query = query.filter(GroupLink.from_group_id == from_group_id)
    if to_group_id:
        query = query.filter(GroupLink.to_group_id == to_group_id)
    if group_id:
        query = query.filter(
            or_(
                GroupLink.from_group_id == group_id,
                GroupLink.to_group_id == group_id,
            )
        )
    if link_type:
        query = query.filter(GroupLink.link_type == link_type)

    return query.order_by(GroupLink.created_at.desc(), GroupLink.id.desc()).all()


def update_group_link(
    link_id: uuid.UUID,
    data: GroupLinkUpdate,
    db: Session,
) -> GroupLink:
    """Update a group link's link_type or note."""
    link = get_group_link_by_id(link_id, db)
    update_dict = data.model_dump(exclude_unset=True)

    if "link_type" in update_dict and update_dict["link_type"] is not None:
        link.link_type = update_dict["link_type"]
    if "note" in update_dict:
        link.note = update_dict["note"].strip() if update_dict["note"] else None

    link.updated_at = datetime.now(UTC)
    db.commit()
    db.refresh(link)
    return link


def delete_group_link(
    link_id: uuid.UUID,
    db: Session,
) -> GroupLink:
    """Soft delete a group link."""
    link = get_group_link_by_id(link_id, db)
    now = datetime.now(UTC)
    link.deleted_at = now
    link.updated_at = now
    db.commit()
    db.refresh(link)
    return link

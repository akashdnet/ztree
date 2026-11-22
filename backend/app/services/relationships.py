import uuid
from datetime import UTC, datetime

from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.core.errors import ConflictError, NotFoundError, ValidationError
from app.models.person import Person
from app.models.relation_type import RelationType
from app.models.relationship import Relationship, RelationshipHistory
from app.schemas.person import PersonSummary
from app.schemas.relationship import (
    RelationshipCreate,
    RelationshipResponse,
    RelationshipUpdate,
)
from app.services.media import StorageBackend, get_person_photo_urls, get_storage_backend
from app.utils.bn_text import fold
from app.utils.uuid7 import uuid7


def serialize_person_summary(
    person: Person, storage: StorageBackend | None = None
) -> PersonSummary:
    """Serialize Person into minimal PersonSummary with photo URLs (§8.3)."""
    storage = storage or get_storage_backend()
    p_url, p_thumb = get_person_photo_urls(person, storage)
    return PersonSummary(
        id=person.id,
        full_name=person.full_name,
        surname=person.surname,
        nickname=person.nickname,
        gender=person.gender,
        occupation=person.occupation,
        is_self=person.is_self,
        photo_key=person.photo_key,
        photo_thumb_key=person.photo_thumb_key,
        photo_url=p_url,
        photo_thumb_url=p_thumb,
    )


def build_relationship_search_text(custom_label: str | None, note: str | None) -> str:
    """Fold custom_label and note into search_text (§5.2, §7.2)."""
    parts = []
    if custom_label and custom_label.strip():
        parts.append(custom_label.strip())
    if note and note.strip():
        parts.append(note.strip())
    raw = " ".join(parts)
    return fold(raw) if raw else ""


def log_relationship_history(
    relationship_id: uuid.UUID,
    field: str,
    old_value: str | None,
    new_value: str | None,
    db: Session,
) -> RelationshipHistory:
    """Append entry to relationship_history (§5.2, §8.3)."""
    entry = RelationshipHistory(
        relationship_id=relationship_id,
        at=datetime.now(UTC),
        field=field,
        old_value=old_value,
        new_value=new_value,
    )
    db.add(entry)
    return entry


def resolve_perspective(
    rel: Relationship,
    perspective_person_id: uuid.UUID | None,
    db: Session,
    storage: StorageBackend | None = None,
) -> RelationshipResponse:
    """Resolve perspective fields (other_person, my_role, their_role) for a given participant (§8.3)."""
    if perspective_person_id is None:
        perspective_person_id = rel.person_a_id

    if perspective_person_id != rel.person_a_id and perspective_person_id != rel.person_b_id:
        raise ValidationError(
            f"Perspective person {perspective_person_id} is not a participant in relationship {rel.id}",
            code="invalid_perspective",
        )

    rel_type = db.query(RelationType).filter(RelationType.code == rel.type_code).first()
    inv_code = rel_type.inverse_code if rel_type else None
    inv_rel_type = (
        db.query(RelationType).filter(RelationType.code == inv_code).first() if inv_code else None
    )

    if perspective_person_id == rel.person_a_id:
        other_person_id = rel.person_b_id
        my_role = rel.type_code
        their_role = inv_code or (
            rel.type_code if (rel_type and rel_type.is_symmetric) else rel.type_code
        )
        my_role_label_bn = rel_type.label_bn if rel_type else None
        my_role_label_en = rel_type.label_en if rel_type else None
        their_role_label_bn = inv_rel_type.label_bn if inv_rel_type else my_role_label_bn
        their_role_label_en = inv_rel_type.label_en if inv_rel_type else my_role_label_en
    else:
        other_person_id = rel.person_a_id
        my_role = inv_code or (
            rel.type_code if (rel_type and rel_type.is_symmetric) else rel.type_code
        )
        their_role = rel.type_code
        my_role_label_bn = (
            inv_rel_type.label_bn if inv_rel_type else (rel_type.label_bn if rel_type else None)
        )
        my_role_label_en = (
            inv_rel_type.label_en if inv_rel_type else (rel_type.label_en if rel_type else None)
        )
        their_role_label_bn = rel_type.label_bn if rel_type else None
        their_role_label_en = rel_type.label_en if rel_type else None

    other_person = db.query(Person).filter(Person.id == other_person_id).first()
    other_summary = serialize_person_summary(other_person, storage) if other_person else None

    return RelationshipResponse(
        id=rel.id,
        person_a_id=rel.person_a_id,
        person_b_id=rel.person_b_id,
        type_code=rel.type_code,
        category=rel.category,
        strength=rel.strength,
        status=rel.status,
        custom_label=rel.custom_label,
        note=rel.note,
        since_year=rel.since_year,
        search_text=rel.search_text,
        created_at=rel.created_at,
        updated_at=rel.updated_at,
        sync_seq=rel.sync_seq,
        other_person=other_summary,
        my_role=my_role,
        their_role=their_role,
        my_role_label_bn=my_role_label_bn,
        my_role_label_en=my_role_label_en,
        their_role_label_bn=their_role_label_bn,
        their_role_label_en=their_role_label_en,
    )


def create_relationship(
    data: RelationshipCreate,
    db: Session,
    commit: bool = True,
) -> Relationship:
    """Create a relationship with canonical ordering and history logging (§5.2, §8.3)."""
    # 1. Idempotency check (§3.3)
    if data.id is not None:
        existing = db.query(Relationship).filter(Relationship.id == data.id).first()
        if existing:
            return existing

    # 2. Participants validation
    x_id = data.person_x_id
    y_id = data.person_y_id

    if x_id is None or y_id is None:
        raise ValidationError(
            "Both participants (person_x_id, person_y_id) are required", code="missing_participants"
        )

    if x_id == y_id:
        raise ValidationError(
            "Cannot create a relationship between a person and themselves", code="self_relationship"
        )

    person_x = db.query(Person).filter(Person.id == x_id, Person.deleted_at.is_(None)).first()
    if not person_x:
        raise NotFoundError(f"Person {x_id} not found", code="person_not_found")

    person_y = db.query(Person).filter(Person.id == y_id, Person.deleted_at.is_(None)).first()
    if not person_y:
        raise NotFoundError(f"Person {y_id} not found", code="person_not_found")

    # 3. Lookup relation type
    type_code_x_to_y = data.type_code_x_to_y
    rel_type = db.query(RelationType).filter(RelationType.code == type_code_x_to_y).first()
    if not rel_type:
        raise ValidationError(
            f"Invalid relation type code: {type_code_x_to_y}", code="invalid_relation_type"
        )

    # 4. Canonical ordering (a < b) & inverse type derivation (§5.2, §8.3)
    if x_id < y_id:
        person_a_id = x_id
        person_b_id = y_id
        stored_type_code = type_code_x_to_y
        stored_category = rel_type.category
    else:
        person_a_id = y_id
        person_b_id = x_id
        inverse_code = rel_type.inverse_code or (rel_type.code if rel_type.is_symmetric else None)
        if not inverse_code:
            inverse_code = rel_type.code
        stored_type_code = inverse_code
        inv_type = db.query(RelationType).filter(RelationType.code == stored_type_code).first()
        stored_category = inv_type.category if inv_type else rel_type.category

    # 5. Enforce uniqueness on (person_a_id, person_b_id, type_code) for active relationships
    existing_active = (
        db.query(Relationship)
        .filter(
            Relationship.person_a_id == person_a_id,
            Relationship.person_b_id == person_b_id,
            Relationship.type_code == stored_type_code,
            Relationship.deleted_at.is_(None),
        )
        .first()
    )
    if existing_active:
        raise ConflictError(
            f"Active relationship between {person_a_id} and {person_b_id} of type '{stored_type_code}' already exists",
            code="relationship_exists",
        )

    # 6. Build search_text
    st = build_relationship_search_text(data.custom_label, data.note)

    # 7. Create entity
    rel = Relationship(
        id=data.id or uuid7(),
        person_a_id=person_a_id,
        person_b_id=person_b_id,
        category=stored_category,
        type_code=stored_type_code,
        strength=data.strength,
        status=data.status,
        custom_label=data.custom_label.strip() if data.custom_label else None,
        note=data.note.strip() if data.note else None,
        since_year=data.since_year,
        search_text=st,
    )
    db.add(rel)
    db.flush()

    # 8. Append history
    log_relationship_history(
        relationship_id=rel.id,
        field="created",
        old_value=None,
        new_value=stored_type_code,
        db=db,
    )

    if commit:
        db.commit()
        db.refresh(rel)

    return rel


def get_relationship_by_id(
    relationship_id: uuid.UUID,
    db: Session,
    include_deleted: bool = False,
) -> Relationship:
    """Retrieve relationship by ID (§8.3)."""
    query = db.query(Relationship).filter(Relationship.id == relationship_id)
    if not include_deleted:
        query = query.filter(Relationship.deleted_at.is_(None))
    rel = query.first()
    if not rel:
        raise NotFoundError(
            f"Relationship {relationship_id} not found", code="relationship_not_found"
        )
    return rel


def update_relationship(
    relationship_id: uuid.UUID,
    data: RelationshipUpdate,
    db: Session,
) -> Relationship:
    """Update relationship strength, status, custom_label, note, since_year with history (§8.3)."""
    rel = get_relationship_by_id(relationship_id, db)

    # Check status change
    if data.status is not None and data.status != rel.status:
        log_relationship_history(
            relationship_id=rel.id,
            field="status",
            old_value=rel.status,
            new_value=data.status,
            db=db,
        )
        rel.status = data.status

    # Check strength change
    if data.strength is not None and data.strength != rel.strength:
        log_relationship_history(
            relationship_id=rel.id,
            field="strength",
            old_value=str(rel.strength),
            new_value=str(data.strength),
            db=db,
        )
        rel.strength = data.strength

    if data.custom_label is not None:
        rel.custom_label = data.custom_label.strip() if data.custom_label else None

    if data.note is not None:
        rel.note = data.note.strip() if data.note else None

    if data.since_year is not None:
        rel.since_year = data.since_year

    rel.search_text = build_relationship_search_text(rel.custom_label, rel.note)
    rel.updated_at = datetime.now(UTC)

    db.commit()
    db.refresh(rel)
    return rel


def soft_delete_relationship(relationship_id: uuid.UUID, db: Session) -> None:
    """Soft delete relationship and record history (§8.3)."""
    rel = get_relationship_by_id(relationship_id, db)
    rel.deleted_at = datetime.now(UTC)
    rel.updated_at = datetime.now(UTC)
    log_relationship_history(
        relationship_id=rel.id,
        field="deleted",
        old_value=None,
        new_value=rel.status,
        db=db,
    )
    db.commit()


def restore_relationship(relationship_id: uuid.UUID, db: Session) -> Relationship:
    """Restore soft-deleted relationship (§8.3)."""
    rel = get_relationship_by_id(relationship_id, db, include_deleted=True)
    if rel.deleted_at is None:
        return rel

    # Verify participants
    person_a = (
        db.query(Person).filter(Person.id == rel.person_a_id, Person.deleted_at.is_(None)).first()
    )
    person_b = (
        db.query(Person).filter(Person.id == rel.person_b_id, Person.deleted_at.is_(None)).first()
    )
    if not person_a or not person_b:
        raise ConflictError(
            "Cannot restore relationship because one or both participants are deleted",
            code="participant_deleted",
        )

    # Check uniqueness
    existing = (
        db.query(Relationship)
        .filter(
            Relationship.person_a_id == rel.person_a_id,
            Relationship.person_b_id == rel.person_b_id,
            Relationship.type_code == rel.type_code,
            Relationship.deleted_at.is_(None),
        )
        .first()
    )
    if existing:
        raise ConflictError(
            f"An active relationship of type '{rel.type_code}' already exists between these persons",
            code="relationship_exists",
        )

    rel.deleted_at = None
    rel.updated_at = datetime.now(UTC)
    log_relationship_history(
        relationship_id=rel.id,
        field="restored",
        old_value=None,
        new_value=rel.status,
        db=db,
    )
    db.commit()
    db.refresh(rel)
    return rel


def get_relationship_history(
    relationship_id: uuid.UUID,
    db: Session,
) -> list[RelationshipHistory]:
    """Retrieve history log for relationship (§5.2, §8.3)."""
    get_relationship_by_id(relationship_id, db, include_deleted=True)
    return (
        db.query(RelationshipHistory)
        .filter(RelationshipHistory.relationship_id == relationship_id)
        .order_by(RelationshipHistory.at.asc())
        .all()
    )


def get_person_relationships(
    person_id: uuid.UUID,
    db: Session,
    category: str | None = None,
    status: str | None = None,
    sort_by: str = "updated_at",
    sort_order: str = "desc",
    include_deleted: bool = False,
    storage: StorageBackend | None = None,
) -> list[RelationshipResponse]:
    """Retrieve relationships for a person from their perspective (§8.3)."""
    person = db.query(Person).filter(Person.id == person_id)
    if not include_deleted:
        person = person.filter(Person.deleted_at.is_(None))
    if not person.first():
        raise NotFoundError(f"Person {person_id} not found", code="person_not_found")

    query = db.query(Relationship).filter(
        or_(Relationship.person_a_id == person_id, Relationship.person_b_id == person_id)
    )

    if not include_deleted:
        query = query.filter(Relationship.deleted_at.is_(None))

    if category:
        query = query.filter(Relationship.category == category)

    if status:
        query = query.filter(Relationship.status == status)

    # Sort field
    valid_sort_fields = {
        "updated_at": Relationship.updated_at,
        "created_at": Relationship.created_at,
        "strength": Relationship.strength,
        "since_year": Relationship.since_year,
        "category": Relationship.category,
    }
    col = valid_sort_fields.get(sort_by, Relationship.updated_at)
    if sort_order.lower() == "asc":
        query = query.order_by(col.asc(), Relationship.id.asc())
    else:
        query = query.order_by(col.desc(), Relationship.id.desc())

    rels = query.all()

    return [resolve_perspective(r, person_id, db, storage=storage) for r in rels]


def group_relationships_by_category(
    items: list[RelationshipResponse],
) -> dict[str, list[RelationshipResponse]]:
    """Group list of relationship responses by category (§8.3)."""
    grouped: dict[str, list[RelationshipResponse]] = {
        "family": [],
        "social": [],
        "power": [],
        "business": [],
        "conflict": [],
    }
    for item in items:
        if item.category not in grouped:
            grouped[item.category] = []
        grouped[item.category].append(item)
    return grouped

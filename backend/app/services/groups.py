import uuid
from datetime import UTC, datetime

from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.core.errors import ConflictError, NotFoundError, ValidationError
from app.models.group import FamilyGroup, GroupMember
from app.models.person import Person
from app.models.relationship import Relationship
from app.schemas.group import (
    GroupCreate,
    GroupMemberCreate,
    GroupMemberMoveRequest,
    GroupMemberResponse,
    GroupResponse,
    GroupTreeResponse,
    GroupUpdate,
)
from app.services.media import StorageBackend, get_storage_backend
from app.services.persons import validate_and_fill_locations
from app.services.relationships import serialize_person_summary
from app.utils.bn_text import fold
from app.utils.uuid7 import uuid7


def build_group_search_text(name: str, para_village: str | None, note: str | None) -> str:
    """Fold name, para_village, and note into search_text (§5.2, §7.2)."""
    parts = [name]
    if para_village and para_village.strip():
        parts.append(para_village.strip())
    if note and note.strip():
        parts.append(note.strip())
    raw = " ".join(parts)
    return fold(raw) if raw else ""


def calculate_group_depth(group: FamilyGroup, db: Session) -> int:
    """Calculate depth of a group in its hierarchy (root = 1, max = 3) (§5.2)."""
    depth = 1
    current = group
    while current.parent_group_id is not None:
        depth += 1
        current = db.query(FamilyGroup).filter(FamilyGroup.id == current.parent_group_id).first()
        if not current:
            break
    return depth


def get_group_descendant_ids(group_id: uuid.UUID, db: Session) -> list[uuid.UUID]:
    """Retrieve all descendant group IDs including group_id itself."""
    descendant_ids = [group_id]
    frontier = [group_id]
    while frontier:
        children = (
            db.query(FamilyGroup.id)
            .filter(
                FamilyGroup.parent_group_id.in_(frontier),
                FamilyGroup.deleted_at.is_(None),
            )
            .all()
        )
        child_ids = [c[0] for c in children]
        descendant_ids.extend(child_ids)
        frontier = child_ids
    return descendant_ids


def serialize_group(group: FamilyGroup, db: Session) -> GroupResponse:
    """Serialize FamilyGroup into GroupResponse with counts and location names."""
    depth = calculate_group_depth(group, db)

    member_count = (
        db.query(GroupMember)
        .filter(GroupMember.group_id == group.id, GroupMember.deleted_at.is_(None))
        .count()
    )

    all_ids = get_group_descendant_ids(group.id, db)
    effective_count = (
        db.query(GroupMember)
        .filter(GroupMember.group_id.in_(all_ids), GroupMember.deleted_at.is_(None))
        .count()
    )

    return GroupResponse(
        id=group.id,
        name=group.name,
        kind=group.kind,
        parent_group_id=group.parent_group_id,
        root_group_id=group.root_group_id,
        anchor_person_id=group.anchor_person_id,
        division_id=group.division_id,
        district_id=group.district_id,
        upazila_id=group.upazila_id,
        division_name=group.division_name,
        district_name=group.district_name,
        upazila_name=group.upazila_name,
        para_village=group.para_village,
        note=group.note,
        search_text=group.search_text,
        created_at=group.created_at,
        updated_at=group.updated_at,
        sync_seq=group.sync_seq,
        member_count=member_count,
        effective_member_count=effective_count,
        depth=depth,
    )


def serialize_group_member(
    member: GroupMember,
    db: Session,
    storage: StorageBackend | None = None,
) -> GroupMemberResponse:
    """Serialize GroupMember with person summary."""
    person_obj = db.query(Person).filter(Person.id == member.person_id).first()
    summary = serialize_person_summary(person_obj, storage) if person_obj else None
    return GroupMemberResponse(
        id=member.id,
        group_id=member.group_id,
        person_id=member.person_id,
        root_group_id=member.root_group_id,
        role_label=member.role_label,
        note=member.note,
        created_at=member.created_at,
        updated_at=member.updated_at,
        sync_seq=member.sync_seq,
        person=summary,
    )


def create_group(data: GroupCreate, db: Session) -> FamilyGroup:
    """Create a new group or sub-group with depth validation (§5.2, §18 Phase 5)."""
    group_id = uuid7()

    # 1. Location validation & auto-fill
    div_id, dist_id, upz_id = validate_and_fill_locations(
        data.division_id, data.district_id, data.upazila_id, db
    )

    # 2. Anchor person check
    if data.anchor_person_id:
        anchor = (
            db.query(Person)
            .filter(Person.id == data.anchor_person_id, Person.deleted_at.is_(None))
            .first()
        )
        if not anchor:
            raise NotFoundError(
                f"Anchor person {data.anchor_person_id} not found",
                code="anchor_person_not_found",
            )

    # 3. Hierarchy & depth validation (§5.2)
    if data.parent_group_id is not None:
        parent = (
            db.query(FamilyGroup)
            .filter(FamilyGroup.id == data.parent_group_id, FamilyGroup.deleted_at.is_(None))
            .first()
        )
        if not parent:
            raise NotFoundError(
                f"Parent group {data.parent_group_id} not found",
                code="parent_group_not_found",
            )

        if parent.kind != "family":
            raise ValidationError(
                "Sub-groups are only allowed for family groups",
                code="subgroups_not_allowed",
            )

        # Child inherits parent kind
        group_kind = parent.kind
        root_group_id = parent.root_group_id

        # Check depth: parent depth must be < 3
        parent_depth = calculate_group_depth(parent, db)
        if parent_depth >= 3:
            raise ValidationError(
                "Maximum group hierarchy depth of 3 exceeded",
                code="max_depth_exceeded",
            )
    else:
        group_kind = data.kind
        root_group_id = group_id

    st = build_group_search_text(data.name, data.para_village, data.note)

    group = FamilyGroup(
        id=group_id,
        name=data.name.strip(),
        kind=group_kind,
        parent_group_id=data.parent_group_id,
        root_group_id=root_group_id,
        anchor_person_id=data.anchor_person_id,
        division_id=div_id,
        district_id=dist_id,
        upazila_id=upz_id,
        para_village=data.para_village.strip() if data.para_village else None,
        note=data.note.strip() if data.note else None,
        search_text=st,
    )
    db.add(group)
    db.commit()
    db.refresh(group)
    return group


def get_group_by_id(group_id: uuid.UUID, db: Session, include_deleted: bool = False) -> FamilyGroup:
    """Retrieve group by ID."""
    query = db.query(FamilyGroup).filter(FamilyGroup.id == group_id)
    if not include_deleted:
        query = query.filter(FamilyGroup.deleted_at.is_(None))
    group = query.first()
    if not group:
        raise NotFoundError(f"Group {group_id} not found", code="group_not_found")
    return group


def update_group(group_id: uuid.UUID, data: GroupUpdate, db: Session) -> FamilyGroup:
    """Update group properties."""
    group = get_group_by_id(group_id, db)

    if data.anchor_person_id is not None:
        anchor = (
            db.query(Person)
            .filter(Person.id == data.anchor_person_id, Person.deleted_at.is_(None))
            .first()
        )
        if not anchor:
            raise NotFoundError(
                f"Anchor person {data.anchor_person_id} not found",
                code="anchor_person_not_found",
            )
        group.anchor_person_id = data.anchor_person_id

    if data.division_id is not None or data.district_id is not None or data.upazila_id is not None:
        div_id, dist_id, upz_id = validate_and_fill_locations(
            data.division_id or group.division_id,
            data.district_id or group.district_id,
            data.upazila_id or group.upazila_id,
            db,
        )
        group.division_id = div_id
        group.district_id = dist_id
        group.upazila_id = upz_id

    if data.name is not None:
        group.name = data.name.strip()
    if data.para_village is not None:
        group.para_village = data.para_village.strip() if data.para_village else None
    if data.note is not None:
        group.note = data.note.strip() if data.note else None

    group.search_text = build_group_search_text(group.name, group.para_village, group.note)
    group.updated_at = datetime.now(UTC)

    db.commit()
    db.refresh(group)
    return group


def soft_delete_group(group_id: uuid.UUID, db: Session) -> None:
    """Soft delete group, its descendant sub-groups, and member associations."""
    get_group_by_id(group_id, db)
    now = datetime.now(UTC)

    all_ids = get_group_descendant_ids(group_id, db)

    # Soft delete members
    db.query(GroupMember).filter(
        GroupMember.group_id.in_(all_ids),
        GroupMember.deleted_at.is_(None),
    ).update({"deleted_at": now, "updated_at": now}, synchronize_session=False)

    # Soft delete groups
    db.query(FamilyGroup).filter(
        FamilyGroup.id.in_(all_ids),
        FamilyGroup.deleted_at.is_(None),
    ).update({"deleted_at": now, "updated_at": now}, synchronize_session=False)

    db.commit()


def get_group_tree(group_id: uuid.UUID, db: Session) -> GroupTreeResponse:
    """Build nested recursive GroupTreeResponse (§5.2, §18 Phase 5)."""
    group = get_group_by_id(group_id, db)
    resp = serialize_group(group, db)

    # Find children
    children = (
        db.query(FamilyGroup)
        .filter(FamilyGroup.parent_group_id == group_id, FamilyGroup.deleted_at.is_(None))
        .order_by(FamilyGroup.created_at.asc())
        .all()
    )

    child_trees = [get_group_tree(c.id, db) for c in children]

    tree_dict = resp.model_dump()
    tree_dict["children"] = child_trees
    return GroupTreeResponse.model_validate(tree_dict)


def validate_family_membership(person: Person, group: FamilyGroup, db: Session) -> None:
    """Validate family relationship requirement (§12.1).

    For kind='family':
    - If tree already has members: person must have >= 1 active family relationship
      with a member of the same tree.
    - If tree is empty: person must have >= 1 active family relationship with anyone
      (or person.is_self).
    """
    if group.kind != "family":
        return

    # Existing active members in the same tree
    tree_members = (
        db.query(GroupMember.person_id)
        .filter(
            GroupMember.root_group_id == group.root_group_id,
            GroupMember.deleted_at.is_(None),
        )
        .all()
    )
    existing_person_ids = [m[0] for m in tree_members]

    if existing_person_ids:
        # Must have active family relationship with at least one existing member of this tree
        has_rel = (
            db.query(Relationship)
            .filter(
                Relationship.category == "family",
                Relationship.status == "active",
                Relationship.deleted_at.is_(None),
                or_(
                    (Relationship.person_a_id == person.id)
                    & (Relationship.person_b_id.in_(existing_person_ids)),
                    (Relationship.person_b_id == person.id)
                    & (Relationship.person_a_id.in_(existing_person_ids)),
                ),
            )
            .first()
        )
        if not has_rel:
            raise ValidationError(
                f"Person '{person.full_name}' does not have an active family relationship with any existing member of this family tree",
                code="not_family_related",
            )
    else:
        # Empty tree: allow if person is Ego (is_self) or has any active family relationship
        if person.is_self:
            return

        has_any_family_rel = (
            db.query(Relationship)
            .filter(
                Relationship.category == "family",
                Relationship.status == "active",
                Relationship.deleted_at.is_(None),
                or_(Relationship.person_a_id == person.id, Relationship.person_b_id == person.id),
            )
            .first()
        )
        if not has_any_family_rel:
            raise ValidationError(
                f"Person '{person.full_name}' is not self and has no active family relationship to seed a family group",
                code="not_family_related",
            )


def add_group_member(
    group_id: uuid.UUID,
    data: GroupMemberCreate,
    db: Session,
) -> GroupMember:
    """Add member to group with family validation (§12.1) and unique-per-tree constraint (§5.2)."""
    group = get_group_by_id(group_id, db)

    person = (
        db.query(Person).filter(Person.id == data.person_id, Person.deleted_at.is_(None)).first()
    )
    if not person:
        raise NotFoundError(f"Person {data.person_id} not found", code="person_not_found")

    # Enforce unique-per-tree
    existing_in_tree = (
        db.query(GroupMember)
        .filter(
            GroupMember.root_group_id == group.root_group_id,
            GroupMember.person_id == data.person_id,
            GroupMember.deleted_at.is_(None),
        )
        .first()
    )
    if existing_in_tree:
        raise ConflictError(
            f"Person {data.person_id} is already a member of this group tree (in group {existing_in_tree.group_id})",
            code="already_member_in_tree",
        )

    # Family validation
    validate_family_membership(person, group, db)

    member = GroupMember(
        id=uuid7(),
        group_id=group.id,
        person_id=data.person_id,
        root_group_id=group.root_group_id,
        role_label=data.role_label.strip() if data.role_label else None,
        note=data.note.strip() if data.note else None,
    )
    db.add(member)
    db.commit()
    db.refresh(member)
    return member


def remove_group_member(group_id: uuid.UUID, person_id: uuid.UUID, db: Session) -> None:
    """Soft delete group membership."""
    get_group_by_id(group_id, db)
    member = (
        db.query(GroupMember)
        .filter(
            GroupMember.group_id == group_id,
            GroupMember.person_id == person_id,
            GroupMember.deleted_at.is_(None),
        )
        .first()
    )
    if not member:
        raise NotFoundError(
            f"Person {person_id} is not an active member of group {group_id}",
            code="membership_not_found",
        )
    member.deleted_at = datetime.now(UTC)
    member.updated_at = datetime.now(UTC)
    db.commit()


def move_group_member(
    group_id: uuid.UUID,
    person_id: uuid.UUID,
    data: GroupMemberMoveRequest,
    db: Session,
) -> GroupMember:
    """Atomically move a member to another sub-group within the tree or compatible group (§5.2, §18)."""
    get_group_by_id(group_id, db)
    to_group = get_group_by_id(data.to_group_id, db)

    member = (
        db.query(GroupMember)
        .filter(
            GroupMember.group_id == group_id,
            GroupMember.person_id == person_id,
            GroupMember.deleted_at.is_(None),
        )
        .first()
    )
    if not member:
        raise NotFoundError(
            f"Person {person_id} is not an active member of group {group_id}",
            code="membership_not_found",
        )

    if group_id == data.to_group_id:
        if data.role_label is not None:
            member.role_label = data.role_label.strip() if data.role_label else None
        if data.note is not None:
            member.note = data.note.strip() if data.note else None
        member.updated_at = datetime.now(UTC)
        db.commit()
        db.refresh(member)
        return member

    # Atomic move: soft-delete old record, flush, and insert new record
    now = datetime.now(UTC)
    member.deleted_at = now
    member.updated_at = now
    db.flush()

    new_member = GroupMember(
        id=uuid7(),
        group_id=to_group.id,
        person_id=person_id,
        root_group_id=to_group.root_group_id,
        role_label=data.role_label.strip() if data.role_label is not None else member.role_label,
        note=data.note.strip() if data.note is not None else member.note,
    )
    db.add(new_member)
    db.commit()
    db.refresh(new_member)
    return new_member


def get_group_members(
    group_id: uuid.UUID,
    db: Session,
    effective: bool = False,
    storage: StorageBackend | None = None,
) -> list[GroupMemberResponse]:
    """Retrieve group members (direct or effective including all descendant sub-groups) (§5.2)."""
    get_group_by_id(group_id, db)
    storage = storage or get_storage_backend()

    if effective:
        all_ids = get_group_descendant_ids(group_id, db)
        members = (
            db.query(GroupMember)
            .filter(GroupMember.group_id.in_(all_ids), GroupMember.deleted_at.is_(None))
            .order_by(GroupMember.created_at.asc())
            .all()
        )
    else:
        members = (
            db.query(GroupMember)
            .filter(GroupMember.group_id == group_id, GroupMember.deleted_at.is_(None))
            .order_by(GroupMember.created_at.asc())
            .all()
        )

    return [serialize_group_member(m, db, storage) for m in members]


def get_person_groups(person_id: uuid.UUID, db: Session) -> list[GroupResponse]:
    """Retrieve all groups a person is actively a member of (§18 Phase 5)."""
    person = db.query(Person).filter(Person.id == person_id, Person.deleted_at.is_(None)).first()
    if not person:
        raise NotFoundError(f"Person {person_id} not found", code="person_not_found")

    memberships = (
        db.query(GroupMember)
        .filter(GroupMember.person_id == person_id, GroupMember.deleted_at.is_(None))
        .all()
    )

    group_ids = [m.group_id for m in memberships]
    if not group_ids:
        return []

    groups = (
        db.query(FamilyGroup)
        .filter(FamilyGroup.id.in_(group_ids), FamilyGroup.deleted_at.is_(None))
        .all()
    )

    return [serialize_group(g, db) for g in groups]

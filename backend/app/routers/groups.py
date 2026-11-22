import uuid

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.deps import get_current_user
from app.models.group import FamilyGroup
from app.models.user import User
from app.schemas.group import (
    GroupCreate,
    GroupMemberCreate,
    GroupMemberMoveRequest,
    GroupMemberResponse,
    GroupResponse,
    GroupTreeResponse,
    GroupUpdate,
)
from app.services.groups import (
    add_group_member,
    create_group,
    get_group_by_id,
    get_group_members,
    get_group_tree,
    get_person_groups,
    move_group_member,
    remove_group_member,
    serialize_group,
    serialize_group_member,
    soft_delete_group,
    update_group,
)

router = APIRouter(tags=["groups"])


@router.post(
    "/groups",
    response_model=GroupResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_group_endpoint(
    data: GroupCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Create a new group or sub-group (§5.2, §18 Phase 5)."""
    group = create_group(data, db)
    return serialize_group(group, db)


@router.get(
    "/groups",
    response_model=list[GroupResponse],
)
def list_groups_endpoint(
    kind: str | None = Query(
        None, description="Filter by group kind (family, political_circle, friend_gang)"
    ),
    root_only: bool = Query(False, description="Filter only root groups (no parent)"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """List groups with optional filtering."""
    query = db.query(FamilyGroup).filter(FamilyGroup.deleted_at.is_(None))
    if kind:
        query = query.filter(FamilyGroup.kind == kind)
    if root_only:
        query = query.filter(FamilyGroup.parent_group_id.is_(None))
    groups = query.order_by(FamilyGroup.created_at.asc()).all()
    return [serialize_group(g, db) for g in groups]


@router.get(
    "/groups/{group_id}",
    response_model=GroupResponse,
)
def get_group_endpoint(
    group_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Retrieve group details by ID."""
    group = get_group_by_id(group_id, db)
    return serialize_group(group, db)


@router.patch(
    "/groups/{group_id}",
    response_model=GroupResponse,
)
def update_group_endpoint(
    group_id: uuid.UUID,
    data: GroupUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Update group properties."""
    group = update_group(group_id, data, db)
    return serialize_group(group, db)


@router.delete(
    "/groups/{group_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_group_endpoint(
    group_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Soft delete group and sub-groups."""
    soft_delete_group(group_id, db)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get(
    "/groups/{group_id}/tree",
    response_model=GroupTreeResponse,
)
def get_group_tree_endpoint(
    group_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Retrieve recursive hierarchy tree for a group (§5.2, §18)."""
    return get_group_tree(group_id, db)


@router.get(
    "/groups/{group_id}/members",
    response_model=list[GroupMemberResponse],
)
def get_group_members_endpoint(
    group_id: uuid.UUID,
    effective: bool = Query(False, description="Include members of all descendant sub-groups"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Retrieve members of a group (direct or effective)."""
    return get_group_members(group_id, db, effective=effective)


@router.post(
    "/groups/{group_id}/members",
    response_model=GroupMemberResponse,
    status_code=status.HTTP_201_CREATED,
)
def add_group_member_endpoint(
    group_id: uuid.UUID,
    data: GroupMemberCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Add a person to group with family validation (§12.1) and unique-per-tree constraint (§5.2)."""
    member = add_group_member(group_id, data, db)
    return serialize_group_member(member, db)


@router.delete(
    "/groups/{group_id}/members/{person_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def remove_group_member_endpoint(
    group_id: uuid.UUID,
    person_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Remove member from group."""
    remove_group_member(group_id, person_id, db)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/groups/{group_id}/members/{person_id}/move",
    response_model=GroupMemberResponse,
)
def move_group_member_endpoint(
    group_id: uuid.UUID,
    person_id: uuid.UUID,
    data: GroupMemberMoveRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Atomically move a member to another group within the tree (§5.2, §18)."""
    member = move_group_member(group_id, person_id, data, db)
    return serialize_group_member(member, db)


@router.get(
    "/persons/{person_id}/groups",
    response_model=list[GroupResponse],
)
def get_person_groups_endpoint(
    person_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Retrieve all groups a person belongs to (§18 Phase 5)."""
    return get_person_groups(person_id, db)

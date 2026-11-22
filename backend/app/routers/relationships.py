import uuid

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.deps import get_current_user
from app.models.user import User
from app.schemas.relationship import (
    RelationshipCreate,
    RelationshipHistoryResponse,
    RelationshipResponse,
    RelationshipUpdate,
)
from app.services.relationships import (
    create_relationship,
    get_person_relationships,
    get_relationship_by_id,
    get_relationship_history,
    group_relationships_by_category,
    resolve_perspective,
    restore_relationship,
    soft_delete_relationship,
    update_relationship,
)

router = APIRouter(tags=["relationships"])


@router.post(
    "/relationships",
    response_model=RelationshipResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_relationship_endpoint(
    data: RelationshipCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Create a new relationship with canonical ordering & perspective response (§5.2, §8.3, T4.2)."""
    rel = create_relationship(data, db)
    # Return from the perspective of person_x_id (the caller's primary actor)
    return resolve_perspective(rel, perspective_person_id=data.person_x_id, db=db)


@router.get(
    "/relationships/{relationship_id}",
    response_model=RelationshipResponse,
)
def get_relationship_endpoint(
    relationship_id: uuid.UUID,
    perspective_person_id: uuid.UUID | None = Query(
        None, description="Participant person ID for perspective fields"
    ),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Retrieve relationship by ID, optionally resolving perspective (§8.3, T4.2)."""
    rel = get_relationship_by_id(relationship_id, db)
    return resolve_perspective(rel, perspective_person_id=perspective_person_id, db=db)


@router.patch(
    "/relationships/{relationship_id}",
    response_model=RelationshipResponse,
)
def update_relationship_endpoint(
    relationship_id: uuid.UUID,
    data: RelationshipUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Update relationship strength, status, custom_label, note, since_year with history (§8.3, T4.3)."""
    rel = update_relationship(relationship_id, data, db)
    return resolve_perspective(rel, perspective_person_id=rel.person_a_id, db=db)


@router.delete(
    "/relationships/{relationship_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_relationship_endpoint(
    relationship_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Soft delete relationship and record history (§8.3, T4.3)."""
    soft_delete_relationship(relationship_id, db)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/relationships/{relationship_id}/restore",
    response_model=RelationshipResponse,
)
def restore_relationship_endpoint(
    relationship_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Restore soft-deleted relationship (§8.3, T4.3)."""
    rel = restore_relationship(relationship_id, db)
    return resolve_perspective(rel, perspective_person_id=rel.person_a_id, db=db)


@router.get(
    "/relationships/{relationship_id}/history",
    response_model=list[RelationshipHistoryResponse],
)
def get_relationship_history_endpoint(
    relationship_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get audit history log for relationship (§5.2, §8.3, T4.2)."""
    return get_relationship_history(relationship_id, db)


@router.get(
    "/persons/{person_id}/relationships",
    response_model=list[RelationshipResponse] | dict[str, list[RelationshipResponse]],
)
def get_person_relationships_endpoint(
    person_id: uuid.UUID,
    category: str | None = Query(None, description="Filter by relationship category"),
    status: str | None = Query(
        None, description="Filter by relationship status (active, strained, ended)"
    ),
    sort_by: str = Query(
        "updated_at", pattern="^(updated_at|created_at|strength|since_year|category)$"
    ),
    sort_order: str = Query("desc", pattern="^(asc|desc)$"),
    grouped: bool = Query(False, description="Group relationships by category"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """List relationships from person's perspective, groupable and sortable (§8.3, T4.3)."""
    items = get_person_relationships(
        person_id=person_id,
        db=db,
        category=category,
        status=status,
        sort_by=sort_by,
        sort_order=sort_order,
    )
    if grouped:
        return group_relationships_by_category(items)
    return items

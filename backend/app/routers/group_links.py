import uuid

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.deps import get_current_user
from app.models.user import User
from app.schemas.group_link import (
    GroupLinkCreate,
    GroupLinkResponse,
    GroupLinkUpdate,
)
from app.services.group_links import (
    create_group_link,
    delete_group_link,
    format_group_link,
    get_group_link_by_id,
    list_group_links,
    update_group_link,
)

router = APIRouter(prefix="/group-links", tags=["groups"])


@router.post(
    "",
    response_model=GroupLinkResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_group_link_endpoint(
    data: GroupLinkCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Create a new group link between two family groups (§5.2, §18 Phase 5)."""
    link = create_group_link(data, db)
    return format_group_link(link)


@router.get(
    "",
    response_model=list[GroupLinkResponse],
)
def list_group_links_endpoint(
    from_group_id: uuid.UUID | None = Query(None),
    to_group_id: uuid.UUID | None = Query(None),
    group_id: uuid.UUID | None = Query(None),
    link_type: str | None = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """List group links with optional filters."""
    links = list_group_links(
        from_group_id=from_group_id,
        to_group_id=to_group_id,
        group_id=group_id,
        link_type=link_type,
        db=db,
    )
    return [format_group_link(link) for link in links]


@router.get(
    "/{link_id}",
    response_model=GroupLinkResponse,
)
def get_group_link_endpoint(
    link_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Retrieve a single group link by ID."""
    link = get_group_link_by_id(link_id, db)
    return format_group_link(link)


@router.patch(
    "/{link_id}",
    response_model=GroupLinkResponse,
)
def update_group_link_endpoint(
    link_id: uuid.UUID,
    data: GroupLinkUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Update a group link's link_type or note."""
    link = update_group_link(link_id, data, db)
    return format_group_link(link)


@router.delete(
    "/{link_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_group_link_endpoint(
    link_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Soft delete a group link."""
    delete_group_link(link_id, db)
    return Response(status_code=status.HTTP_204_NO_CONTENT)

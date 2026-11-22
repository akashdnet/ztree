import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.constants import DEFAULT_PAGE_LIMIT, MAX_PAGE_LIMIT
from app.core.db import get_db
from app.core.deps import get_current_user
from app.models.user import User
from app.schemas.feed import FeedResponse, FeedTab
from app.services.feed import get_feed

router = APIRouter(prefix="/feed", tags=["feed"])


@router.get(
    "",
    response_model=FeedResponse,
)
def get_feed_endpoint(
    tab: FeedTab = Query(default="smart"),
    person_id: uuid.UUID | None = Query(default=None),
    category: str | None = Query(default=None),
    division_id: int | None = Query(default=None),
    district_id: int | None = Query(default=None),
    upazila_id: int | None = Query(default=None),
    cursor: str | None = Query(default=None),
    limit: int = Query(default=DEFAULT_PAGE_LIMIT, ge=1, le=MAX_PAGE_LIMIT),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Retrieve time-boosted infinite feed with tabs and filters (§8.5, T6.5)."""
    return get_feed(
        tab=tab,
        person_id=person_id,
        category=category,
        division_id=division_id,
        district_id=district_id,
        upazila_id=upazila_id,
        cursor=cursor,
        limit=limit,
        db=db,
    )

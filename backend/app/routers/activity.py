from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.models.user import User
from app.routers.auth import get_current_user
from app.schemas.activity import ActivityLogListResponse
from app.services.activity import list_activity_logs

router = APIRouter(prefix="/activity-logs", tags=["activity"])


@router.get("", response_model=ActivityLogListResponse)
def get_activity_logs_endpoint(
    entity_type: str | None = Query(default=None),
    action: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ActivityLogListResponse:
    """List chronological audit/activity logs with optional filters."""
    res = list_activity_logs(
        db=db,
        entity_type=entity_type,
        action=action,
        limit=limit,
        offset=offset,
    )
    return ActivityLogListResponse(**res)

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.deps import limiter
from app.models.user import User
from app.routers.auth import get_current_user
from app.schemas.sync import SyncPullResponse, SyncPushRequest, SyncPushResponse
from app.services.sync import pull_sync_changes, push_sync_changes

router = APIRouter(prefix="/sync", tags=["sync"])


@router.get("/pull", response_model=SyncPullResponse)
@limiter.limit("120/minute")
def get_sync_pull_endpoint(
    request: Request,
    since: int = Query(default=0, ge=0),
    limit: int = Query(default=500, ge=1, le=1000),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> SyncPullResponse:
    """Fetch delta changes across all synced tables since sync_seq (§14.1)."""
    result = pull_sync_changes(since=since, limit=limit, db=db)
    return SyncPullResponse(**result)


@router.post("/push", response_model=SyncPushResponse)
@limiter.limit("60/minute")
def post_sync_push_endpoint(
    request: Request,
    payload: SyncPushRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> SyncPushResponse:
    """Push local device changes to server with Last-Write-Wins and ordering (§14.1)."""
    result = push_sync_changes(
        device_id=payload.device_id,
        changes=payload.changes,
        current_user=current_user,
        db=db,
    )
    return SyncPushResponse(**result)

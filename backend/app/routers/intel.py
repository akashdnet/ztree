"""Intel, Alerts, and Decision Support router (§12)."""

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.deps import get_current_user, limiter
from app.graph.store import GraphStore, get_graph
from app.models.user import User
from app.schemas.intel import AlertsResponse
from app.services.intel.alerts import compute_alerts

router = APIRouter(prefix="/intel", tags=["intel"])


@router.get("/alerts", response_model=AlertsResponse)
@limiter.limit("30/minute")
def get_alerts_endpoint(
    request: Request,
    db: Session = Depends(get_db),
    graph: GraphStore = Depends(get_graph),
    current_user: User = Depends(get_current_user),
) -> AlertsResponse:
    """Retrieve signed-graph alerts including double agents and opponent-circle risks (§12.2.1-2)."""
    return compute_alerts(store=graph, db=db)

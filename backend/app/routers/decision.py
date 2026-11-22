"""Decision Engine router (§13)."""

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.deps import get_current_user, limiter
from app.graph.store import GraphStore, get_graph
from app.models.user import User
from app.schemas.decision import (
    ConflictSimulationRequest,
    ConflictSimulationResponse,
)
from app.services.decision.conflict import simulate_conflict_ripple
from app.services.decision.context import DecisionContext

router = APIRouter(prefix="/decision", tags=["decision"])


@router.post("/conflict", response_model=ConflictSimulationResponse)
@limiter.limit("20/minute")
def post_conflict_ripple_endpoint(
    payload: ConflictSimulationRequest,
    request: Request,
    db: Session = Depends(get_db),
    graph: GraphStore = Depends(get_graph),
    current_user: User = Depends(get_current_user),
) -> ConflictSimulationResponse:
    """Run Conflict Ripple simulation against target person (§13.1)."""
    ctx = DecisionContext(db=db, store=graph)
    return simulate_conflict_ripple(target_id=payload.target_id, ctx=ctx)

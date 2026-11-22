"""Predictions router (§11.3, §11.4).

Endpoints:
- `GET /predictions/family`: Logical family inference
- `GET /predictions/links`: Secret link prediction
"""

from typing import Any
import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.deps import get_current_user
from app.graph.store import GraphStore, get_graph
from app.models.user import User
from app.schemas.suggestion import SuggestionEnvelope
from app.services.intel.family_inference import infer_family_relationships
from app.services.intel.secret_links import predict_secret_links

router = APIRouter(prefix="/predictions", tags=["Predictions"])


@router.get(
    "/family",
    response_model=list[SuggestionEnvelope],
    summary="Infer logical family connections",
)
def get_family_predictions(
    person_id: uuid.UUID = Query(..., description="Target person ID"),
    db: Session = Depends(get_db),
    store: GraphStore = Depends(get_graph),
    current_user: User = Depends(get_current_user),
) -> list[SuggestionEnvelope]:
    """Infer unrecorded family connections (missing siblings, grandparents, uncles/aunts, cousins) (§11.3)."""
    return infer_family_relationships(person_id=person_id, db=db, store=store)


@router.get(
    "/links",
    response_model=list[SuggestionEnvelope],
    summary="Predict secret / latent connections",
)
def get_link_predictions(
    person_id: uuid.UUID = Query(..., description="Target person ID"),
    db: Session = Depends(get_db),
    store: GraphStore = Depends(get_graph),
    current_user: User = Depends(get_current_user),
) -> list[SuggestionEnvelope]:
    """Predict secret or unrecorded links based on topological and environmental signals (§11.4)."""
    return predict_secret_links(person_id=person_id, db=db, store=store)

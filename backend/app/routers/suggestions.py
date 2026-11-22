"""Suggestions router (§11.1, §11.2, §11.6).

Endpoints:
- `GET /suggestions/person/{id}`: Profile auto-suggestions
- `GET /suggestions/group/{id}`: Group member suggestions
- `GET /suggestions/person-groups/{id}`: Groups for a person
- `POST /suggestions/dismiss`: Dismiss suggestion
- `DELETE /suggestions/dismiss/{id}`: Un-dismiss suggestion
"""

import uuid
from typing import Any

from fastapi import APIRouter, Depends, Path as FastAPIPath
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.deps import get_current_user
from app.core.errors import NotFoundError
from app.graph.store import GraphStore, get_graph
from app.models.user import User
from app.schemas.suggestion import (
    DismissRequest,
    DismissResponse,
    SuggestionEnvelope,
)
from app.services.intel.dismissals import dismiss_suggestion, undismiss_suggestion
from app.services.intel.group_suggestions import (
    get_group_member_suggestions,
    get_person_group_suggestions,
)
from app.services.intel.profile_suggestions import get_profile_suggestions

router = APIRouter(prefix="/suggestions", tags=["Suggestions"])


@router.get(
    "/person/{person_id}",
    response_model=list[SuggestionEnvelope],
    summary="Get profile auto-suggestions for a person",
)
def get_person_suggestions(
    person_id: uuid.UUID = FastAPIPath(..., description="Target person ID"),
    db: Session = Depends(get_db),
    store: GraphStore = Depends(get_graph),
    current_user: User = Depends(get_current_user),
) -> list[SuggestionEnvelope]:
    """Return top 20 candidate connections for profile (§11.1)."""
    return get_profile_suggestions(person_id=person_id, db=db, store=store)


@router.get(
    "/group/{group_id}",
    response_model=list[SuggestionEnvelope],
    summary="Get member suggestions for a group",
)
def get_group_suggestions(
    group_id: uuid.UUID = FastAPIPath(..., description="Target group ID"),
    db: Session = Depends(get_db),
    store: GraphStore = Depends(get_graph),
    current_user: User = Depends(get_current_user),
) -> list[SuggestionEnvelope]:
    """Return top 30 candidate members for a family group (§11.2)."""
    return get_group_member_suggestions(group_id=group_id, db=db, store=store)


@router.get(
    "/person-groups/{person_id}",
    response_model=list[SuggestionEnvelope],
    summary="Get group suggestions for a person",
)
def get_groups_for_person(
    person_id: uuid.UUID = FastAPIPath(..., description="Target person ID"),
    db: Session = Depends(get_db),
    store: GraphStore = Depends(get_graph),
    current_user: User = Depends(get_current_user),
) -> list[SuggestionEnvelope]:
    """Return top 5 candidate groups for a person to join (§11.2)."""
    return get_person_group_suggestions(person_id=person_id, db=db, store=store)


@router.post(
    "/dismiss",
    response_model=DismissResponse,
    summary="Dismiss a suggestion",
)
def dismiss_suggestion_endpoint(
    data: DismissRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> DismissResponse:
    """Record a dismissal key to prevent suggestion redisplay (§11.6)."""
    item = dismiss_suggestion(
        kind=data.kind,
        key=data.key,
        payload=data.payload,
        db=db,
    )
    return DismissResponse(
        id=str(item.id),
        kind=item.kind,
        key=item.key,
        dismissed=True,
    )


@router.delete(
    "/dismiss/{dismissal_id}",
    summary="Un-dismiss a suggestion",
)
def undismiss_suggestion_endpoint(
    dismissal_id: uuid.UUID = FastAPIPath(..., description="Dismissal record ID"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict[str, Any]:
    """Reactivate a previously dismissed suggestion (§11.6)."""
    success = undismiss_suggestion(dismissal_id=dismissal_id, db=db)
    if not success:
        raise NotFoundError("Dismissal record not found", code="dismissal_not_found")
    return {"status": "ok", "un_dismissed": True}

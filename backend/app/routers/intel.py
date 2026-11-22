"""Intel, Alerts, and Decision Support router (§12)."""

import uuid

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.deps import get_current_user, limiter
from app.graph.store import GraphStore, get_graph
from app.models.user import User
from app.schemas.intel import (
    AlertsResponse,
    DossierResponse,
    DuplicateCandidatesResponse,
    PersonBehavioralMetricsResponse,
    StressClusterResponse,
    TimePatternsResponse,
)
from app.services.intel.alerts import compute_alerts
from app.services.intel.behavioral import compute_person_metrics
from app.services.intel.clusters import compute_stress_clusters
from app.services.intel.dossier import get_or_generate_dossier
from app.services.intel.duplicates import find_duplicate_candidates
from app.services.intel.time_patterns import compute_time_patterns

router = APIRouter(prefix="/intel", tags=["intel"])


@router.get("/alerts", response_model=AlertsResponse)
@limiter.limit("30/minute")
def get_alerts_endpoint(
    request: Request,
    db: Session = Depends(get_db),
    graph: GraphStore = Depends(get_graph),
    current_user: User = Depends(get_current_user),
) -> AlertsResponse:
    """Retrieve signed-graph alerts including double agents, opponent risks, and auto-clusters (§12.2)."""
    return compute_alerts(store=graph, db=db)


@router.get("/stress-clusters", response_model=StressClusterResponse)
@limiter.limit("30/minute")
def get_stress_clusters_endpoint(
    request: Request,
    db: Session = Depends(get_db),
    graph: GraphStore = Depends(get_graph),
    current_user: User = Depends(get_current_user),
) -> StressClusterResponse:
    """Retrieve stress clusters over strained and conflict edges with severity scoring (§12.3.7)."""
    return compute_stress_clusters(store=graph, db=db)


@router.get("/duplicates", response_model=DuplicateCandidatesResponse)
@limiter.limit("30/minute")
def get_duplicate_candidates_endpoint(
    request: Request,
    db: Session = Depends(get_db),
    graph: GraphStore = Depends(get_graph),
    current_user: User = Depends(get_current_user),
) -> DuplicateCandidatesResponse:
    """Retrieve potential duplicate profile candidates for merging (§12.2.4)."""
    return find_duplicate_candidates(db=db, store=graph)


@router.get("/person/{person_id}/metrics", response_model=PersonBehavioralMetricsResponse)
@limiter.limit("30/minute")
def get_person_metrics_endpoint(
    person_id: uuid.UUID,
    request: Request,
    db: Session = Depends(get_db),
    graph: GraphStore = Depends(get_graph),
    current_user: User = Depends(get_current_user),
) -> PersonBehavioralMetricsResponse:
    """Retrieve behavioral metrics for a person (§12.3)."""
    return compute_person_metrics(person_id=person_id, db=db, store=graph)


@router.get("/time-patterns", response_model=TimePatternsResponse)
@limiter.limit("30/minute")
def get_time_patterns_endpoint(
    request: Request,
    person_id: uuid.UUID | None = None,
    db: Session = Depends(get_db),
    graph: GraphStore = Depends(get_graph),
    current_user: User = Depends(get_current_user),
) -> TimePatternsResponse:
    """Retrieve time patterns and synchronous activity detection (§12.4)."""
    return compute_time_patterns(db=db, store=graph, person_id=person_id)


@router.get("/dossier/{person_id}", response_model=DossierResponse)
@limiter.limit("30/minute")
def get_dossier_endpoint(
    person_id: uuid.UUID,
    request: Request,
    db: Session = Depends(get_db),
    graph: GraphStore = Depends(get_graph),
    current_user: User = Depends(get_current_user),
) -> DossierResponse:
    """Retrieve or generate evidence-backed dossier for a person (§12.5)."""
    return get_or_generate_dossier(person_id=person_id, db=db, store=graph, force_regenerate=False)


@router.post("/dossier/{person_id}/regenerate", response_model=DossierResponse)
@limiter.limit("10/minute")
def regenerate_dossier_endpoint(
    person_id: uuid.UUID,
    request: Request,
    db: Session = Depends(get_db),
    graph: GraphStore = Depends(get_graph),
    current_user: User = Depends(get_current_user),
) -> DossierResponse:
    """Force re-generate and update dossier cache for a person (§12.5)."""
    return get_or_generate_dossier(person_id=person_id, db=db, store=graph, force_regenerate=True)

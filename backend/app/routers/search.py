from typing import Any

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.constants import OMNI_TOP_PERSONS_LIMIT
from app.core.db import get_db
from app.schemas.search import OmniSearchResponse
from app.services.search import omni_search, search_location_entities

router = APIRouter(prefix="/search", tags=["Search"])


@router.get("/location")
def search_location(
    q: str = Query(..., description="Location search query (Bengali, English, phonetic)"),
    limit: int = Query(default=50, ge=1, le=200, description="Max entities per list"),
    cursor: str | None = Query(default=None, description="Pagination cursor"),
    offset: int = Query(default=0, ge=0, description="Pagination offset"),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Location-based search endpoint (§9.1, §15).

    Resolves query text to matching divisions/districts/upazilas with spelling tolerance,
    and returns matching persons and institutions with counts.
    """
    return search_location_entities(q, db, limit=limit, cursor=cursor, offset=offset)


@router.get("/omni", response_model=OmniSearchResponse)
def get_omni_search(
    q: str = Query(default="", description="Omni search query"),
    limit: int = Query(
        default=OMNI_TOP_PERSONS_LIMIT,
        ge=1,
        le=200,
        description="Max search results",
    ),
    db: Session = Depends(get_db),
) -> OmniSearchResponse:
    """Global Omni Search across 8 weighted sources with snippet generation (§9.2)."""
    return omni_search(q=q, db=db, limit=limit)

from typing import Any

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.services.search import search_location_entities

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

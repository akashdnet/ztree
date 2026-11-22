from typing import Any

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.services.search import resolve_locations

router = APIRouter(prefix="/search", tags=["Search"])


@router.get("/location")
def search_location(
    q: str = Query(..., description="Location search query (Bengali, English, phonetic)"),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Location-based search endpoint (§9.1, §15).

    Resolves query text to matching divisions/districts/upazilas with spelling tolerance.
    """
    matched = resolve_locations(q, db)

    return {
        "matched_locations": matched,
        "persons": [],
        "institutions": [],
        "groups": [],
        "counts": {
            "locations": len(matched),
            "persons": 0,
            "institutions": 0,
            "groups": 0,
        },
    }

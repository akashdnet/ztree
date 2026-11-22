import hashlib
import json

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.models.relation_type import RelationType

router = APIRouter(tags=["Reference"])


@router.get("/relation-types")
def get_relation_types(request: Request, db: Session = Depends(get_db)) -> Response:
    """Return relation types catalog with ETag caching (§14.1, §15)."""
    types = db.query(RelationType).order_by(RelationType.category, RelationType.code).all()

    items = [
        {
            "code": t.code,
            "category": t.category,
            "label_bn": t.label_bn,
            "label_en": t.label_en,
            "inverse_code": t.inverse_code,
            "is_symmetric": t.is_symmetric,
            "family_kind": t.family_kind,
            "sign": t.sign,
        }
        for t in types
    ]

    raw_json = json.dumps(items, separators=(",", ":"), ensure_ascii=False)
    etag = f'W/"{hashlib.sha256(raw_json.encode("utf-8")).hexdigest()[:16]}"'

    client_etag = request.headers.get("if-none-match")
    if client_etag and client_etag == etag:
        return Response(status_code=304, headers={"ETag": etag})

    return Response(
        content=raw_json,
        media_type="application/json",
        headers={"ETag": etag, "Cache-Control": "public, max-age=86400"},
    )

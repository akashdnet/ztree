import hashlib
import json

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.models.location import Location

router = APIRouter(tags=["Reference"])


@router.get("/locations")
def get_locations_tree(request: Request, db: Session = Depends(get_db)) -> Response:
    """Return full Bangladesh location hierarchy as a tree with ETag caching (§14.1, §15)."""
    locations = db.query(Location).all()

    # Map by ID
    divisions = []
    districts_by_div = {}
    upazilas_by_dist = {}

    for loc in locations:
        node_data = {
            "id": loc.id,
            "name_bn": loc.name_bn,
            "name_en": loc.name_en,
            "aliases": loc.aliases,
        }
        if loc.level == "division":
            divisions.append({**node_data, "districts": []})
        elif loc.level == "district":
            districts_by_div.setdefault(loc.parent_id, []).append({**node_data, "upazilas": []})
        elif loc.level == "upazila":
            upazilas_by_dist.setdefault(loc.parent_id, []).append(node_data)

    # Nest upazilas into districts
    for dist_list in districts_by_div.values():
        for dist in dist_list:
            dist["upazilas"] = upazilas_by_dist.get(dist["id"], [])

    # Nest districts into divisions
    for div in divisions:
        div["districts"] = districts_by_div.get(div["id"], [])

    tree = {"divisions": sorted(divisions, key=lambda d: d["id"])}
    raw_json = json.dumps(tree, separators=(",", ":"), ensure_ascii=False)
    etag = f'W/"{hashlib.sha256(raw_json.encode("utf-8")).hexdigest()[:16]}"'

    client_etag = request.headers.get("if-none-match")
    if client_etag and client_etag == etag:
        return Response(status_code=304, headers={"ETag": etag})

    return Response(
        content=raw_json,
        media_type="application/json",
        headers={"ETag": etag, "Cache-Control": "public, max-age=86400"},
    )

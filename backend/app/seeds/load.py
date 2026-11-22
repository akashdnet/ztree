import json
from pathlib import Path

from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.core.db import SessionLocal
from app.models.location import Location
from app.models.relation_type import RelationType

SEEDS_DIR = Path(__file__).resolve().parent


def load_relation_types(db: Session) -> int:
    """Load and upsert relation types catalog (§6.1)."""
    file_path = SEEDS_DIR / "relation_types.json"
    if not file_path.exists():
        print(f"Warning: {file_path} not found.")
        return 0

    with open(file_path, encoding="utf-8") as f:
        data = json.load(f)

    count = 0
    for item in data:
        stmt = insert(RelationType).values(
            code=item["code"],
            category=item["category"],
            label_bn=item["label_bn"],
            label_en=item["label_en"],
            inverse_code=item.get("inverse_code"),
            is_symmetric=item.get("is_symmetric", False),
            family_kind=item.get("family_kind"),
            sign=item.get("sign", 1),
        )
        stmt = stmt.on_conflict_do_update(
            index_elements=["code"],
            set_={
                "category": stmt.excluded.category,
                "label_bn": stmt.excluded.label_bn,
                "label_en": stmt.excluded.label_en,
                "inverse_code": stmt.excluded.inverse_code,
                "is_symmetric": stmt.excluded.is_symmetric,
                "family_kind": stmt.excluded.family_kind,
                "sign": stmt.excluded.sign,
            },
        )
        db.execute(stmt)
        count += 1

    db.commit()
    return count


def load_locations(db: Session) -> int:
    """Load and upsert Bangladesh reference locations (§6.2).

    Inserts in level order: division -> district -> upazila.
    """
    file_path = SEEDS_DIR / "bd_locations.json"
    if not file_path.exists():
        print(f"Warning: {file_path} not found.")
        return 0

    with open(file_path, encoding="utf-8") as f:
        locations = json.load(f)

    # Sort so parents are inserted before children
    level_order = {"division": 1, "district": 2, "upazila": 3}
    sorted_locs = sorted(locations, key=lambda x: level_order.get(x["level"], 99))

    count = 0
    for loc in sorted_locs:
        stmt = insert(Location).values(
            id=loc["id"],
            level=loc["level"],
            parent_id=loc.get("parent_id"),
            name_bn=loc["name_bn"],
            name_en=loc["name_en"],
            aliases=loc.get("aliases", []),
            search_text=loc["search_text"],
        )
        stmt = stmt.on_conflict_do_update(
            index_elements=["id"],
            set_={
                "level": stmt.excluded.level,
                "parent_id": stmt.excluded.parent_id,
                "name_bn": stmt.excluded.name_bn,
                "name_en": stmt.excluded.name_en,
                "aliases": stmt.excluded.aliases,
                "search_text": stmt.excluded.search_text,
            },
        )
        db.execute(stmt)
        count += 1

    db.commit()
    return count


def load_all_seeds(db: Session | None = None) -> dict[str, int]:
    """Idempotently seed reference tables (§6.2)."""
    close_db = False
    if db is None:
        db = SessionLocal()
        close_db = True

    try:
        rel_count = load_relation_types(db)
        loc_count = load_locations(db)
        return {
            "relation_types": rel_count,
            "locations": loc_count,
        }
    finally:
        if close_db:
            db.close()

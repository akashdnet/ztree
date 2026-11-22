import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import and_, func, or_
from sqlalchemy.orm import Session

from app.core.constants import (
    LOCATION_BEST_MATCH_LEAD,
    LOCATION_BEST_MATCH_MIN_SIM,
    LOCATION_TRIGRAM_THRESHOLD,
)
from app.core.errors import BadRequestError
from app.core.pagination import decode_cursor
from app.models.institution import Institution
from app.models.location import Location
from app.models.person import Person
from app.schemas.institution import InstitutionResponse
from app.schemas.person import PersonResponse
from app.services.media import StorageBackend, get_person_photo_urls, get_storage_backend
from app.utils.bn_text import fold_latin, generate_char_trigrams, search_key


def calculate_jaccard_similarity(text1: str, text2: str) -> float:
    """Calculate character trigram Jaccard similarity (§7.4 fallback & validation)."""
    tg1 = set(generate_char_trigrams(text1))
    tg2 = set(generate_char_trigrams(text2))
    if not tg1 or not tg2:
        return 0.0
    intersection = len(tg1 & tg2)
    union = len(tg1 | tg2)
    return intersection / union if union > 0 else 0.0


def resolve_locations(q: str, db: Session) -> list[dict[str, Any]]:
    """Resolve query text to top matching locations (§9.1 steps 1–2).

    1. k = search_key(q) and kl = fold_latin(q).
    2. Exact match on folded name/alias, prefix match, or trigram similarity >= 0.35.
    3. Keep top 3 candidates; if best similarity >= 0.5 and leads 2nd by >= 0.1, use only best.
    """
    if not q or not q.strip():
        return []

    query_str = q.strip()
    k = search_key(query_str)
    kl = fold_latin(query_str)

    all_locations = db.query(Location).all()
    candidates = []

    for loc in all_locations:
        loc_name_bn_folded = search_key(loc.name_bn)
        loc_name_en_folded = search_key(loc.name_en)
        loc_latin_folded = fold_latin(loc.name_en)
        aliases_latin = [fold_latin(a) for a in loc.aliases]

        sim = 0.0
        match_type = "trigram"

        # 1. Exact match
        if (
            k == loc_name_bn_folded
            or k == loc_name_en_folded
            or (kl and kl == loc_latin_folded)
            or (kl and kl in aliases_latin)
            or any(k == search_key(a) for a in loc.aliases)
        ):
            sim = 1.0
            match_type = "exact"
        # 2. Prefix match
        elif (
            loc_name_bn_folded.startswith(k)
            or loc_name_en_folded.startswith(k)
            or (kl and loc_latin_folded.startswith(kl))
            or any(search_key(a).startswith(k) for a in loc.aliases)
        ):
            sim = 0.85
            match_type = "prefix"
        else:
            # 3. Trigram similarity
            # Try DB pg_trgm similarity or Python fallback
            best_sim = 0.0
            for target_text in [loc.name_bn, loc.name_en] + loc.aliases:
                sim_val = calculate_jaccard_similarity(query_str, target_text)
                if sim_val > best_sim:
                    best_sim = sim_val

            # Also check if query is substring
            if k in loc.search_text or (kl and kl in loc.name_en.lower()):
                best_sim = max(best_sim, 0.70)

            sim = best_sim

        if sim >= LOCATION_TRIGRAM_THRESHOLD:
            candidates.append(
                {
                    "id": loc.id,
                    "level": loc.level,
                    "parent_id": loc.parent_id,
                    "name_bn": loc.name_bn,
                    "name_en": loc.name_en,
                    "similarity": round(sim, 4),
                    "match_type": match_type,
                }
            )

    # Sort descending by similarity
    candidates.sort(key=lambda x: x["similarity"], reverse=True)

    if not candidates:
        return []

    top_candidates = candidates[:3]

    # Pruning rule (§9.1): if best >= 0.5 and leads 2nd by >= 0.1 -> use only best
    if len(top_candidates) > 1:
        best_sim = top_candidates[0]["similarity"]
        second_sim = top_candidates[1]["similarity"]
        if (
            best_sim >= LOCATION_BEST_MATCH_MIN_SIM
            and (best_sim - second_sim) >= LOCATION_BEST_MATCH_LEAD
        ):
            top_candidates = [top_candidates[0]]

    return top_candidates


def get_location_descendant_ids(location_ids: list[int], db: Session) -> dict[str, set[int]]:
    """Retrieve all descendant IDs (divisions, districts, upazilas) for given location IDs."""
    if not location_ids:
        return {"divisions": set(), "districts": set(), "upazilas": set()}

    locations = db.query(Location).filter(Location.id.in_(location_ids)).all()

    divisions = {loc.id for loc in locations if loc.level == "division"}
    districts = {loc.id for loc in locations if loc.level == "district"}
    upazilas = {loc.id for loc in locations if loc.level == "upazila"}

    # If division, fetch all child districts and grandchild upazilas
    if divisions:
        child_districts = (
            db.query(Location.id)
            .filter(
                Location.level == "district",
                Location.parent_id.in_(divisions),
            )
            .all()
        )
        for (d_id,) in child_districts:
            districts.add(d_id)

    # If district, fetch all child upazilas
    if districts:
        child_upazilas = (
            db.query(Location.id)
            .filter(
                Location.level == "upazila",
                Location.parent_id.in_(districts),
            )
            .all()
        )
        for (u_id,) in child_upazilas:
            upazilas.add(u_id)

    return {
        "divisions": divisions,
        "districts": districts,
        "upazilas": upazilas,
    }


def serialize_person(person: Person, storage: StorageBackend | None = None) -> PersonResponse:
    """Serialize Person model instance to PersonResponse with photo presigned URLs."""
    storage = storage or get_storage_backend()
    p_url, p_thumb = get_person_photo_urls(person, storage)
    resp = PersonResponse.model_validate(person)
    resp.photo_url = p_url
    resp.photo_thumb_url = p_thumb
    return resp


def serialize_institution(inst: Institution) -> InstitutionResponse:
    """Serialize Institution model instance to InstitutionResponse."""
    return InstitutionResponse.model_validate(inst)


def search_location_entities(
    q: str,
    db: Session,
    limit: int = 50,
    cursor: str | None = None,
    offset: int = 0,
) -> dict[str, Any]:
    """Search for locations, persons, and institutions by location query (§9.1).

    1. Resolves query text to matching divisions/districts/upazilas.
    2. Collects persons where division_id, district_id, or upazila_id matches,
       or para_village matches (ILIKE or trigram similarity >= 0.45).
    3. Collects institutions where division_id, district_id, or upazila_id matches,
       or para_village matches.
    4. Returns matched_locations, persons, institutions, groups, and counts.
    """
    if not q or not q.strip():
        return {
            "matched_locations": [],
            "persons": [],
            "institutions": [],
            "groups": [],
            "counts": {
                "locations": 0,
                "persons": 0,
                "institutions": 0,
                "groups": 0,
            },
        }

    query_str = q.strip()
    k = search_key(query_str)
    kl = fold_latin(query_str)

    # 1. Resolve locations
    matched_locations = resolve_locations(query_str, db)
    matched_ids = [m["id"] for m in matched_locations]

    # Get descendant IDs for comprehensive location matching
    descendants = get_location_descendant_ids(matched_ids, db)
    all_loc_ids = (
        descendants["divisions"]
        | descendants["districts"]
        | descendants["upazilas"]
        | set(matched_ids)
    )

    # 2. Build para_village conditions
    # Check ILIKE with search_key, query_str, or fold_latin, plus trigram similarity >= 0.45
    person_para_conds = [
        Person.para_village.ilike(f"%{k}%"),
        Person.para_village.ilike(f"%{query_str}%"),
        func.similarity(Person.para_village, query_str) >= 0.45,
        func.similarity(Person.para_village, k) >= 0.45,
    ]
    if kl:
        person_para_conds.append(Person.para_village.ilike(f"%{kl}%"))

    inst_para_conds = [
        Institution.para_village.ilike(f"%{k}%"),
        Institution.para_village.ilike(f"%{query_str}%"),
        func.similarity(Institution.para_village, query_str) >= 0.45,
        func.similarity(Institution.para_village, k) >= 0.45,
    ]
    if kl:
        inst_para_conds.append(Institution.para_village.ilike(f"%{kl}%"))

    # 3. Build persons query
    if all_loc_ids:
        person_loc_conds = [
            Person.division_id.in_(all_loc_ids),
            Person.district_id.in_(all_loc_ids),
            Person.upazila_id.in_(all_loc_ids),
        ]
        person_filter = or_(*person_loc_conds, *person_para_conds)
    else:
        person_filter = or_(*person_para_conds)

    person_base = db.query(Person).filter(
        Person.deleted_at.is_(None),
        person_filter,
    )
    total_persons = person_base.count()

    person_query = person_base
    if cursor:
        try:
            cursor_k, cursor_id = decode_cursor(cursor)
            cursor_dt = datetime.fromisoformat(cursor_k)
            cursor_uuid = uuid.UUID(cursor_id)
            person_query = person_query.filter(
                or_(
                    Person.created_at < cursor_dt,
                    and_(Person.created_at == cursor_dt, Person.id < cursor_uuid),
                )
            )
        except Exception as exc:
            raise BadRequestError(f"Invalid cursor: {exc}") from exc
    elif offset > 0:
        person_query = person_query.offset(offset)

    person_items = (
        person_query.order_by(Person.created_at.desc(), Person.id.desc()).limit(limit).all()
    )

    # 4. Build institutions query
    if all_loc_ids:
        inst_loc_conds = [
            Institution.division_id.in_(all_loc_ids),
            Institution.district_id.in_(all_loc_ids),
            Institution.upazila_id.in_(all_loc_ids),
        ]
        inst_filter = or_(*inst_loc_conds, *inst_para_conds)
    else:
        inst_filter = or_(*inst_para_conds)

    inst_base = db.query(Institution).filter(
        Institution.deleted_at.is_(None),
        inst_filter,
    )
    total_institutions = inst_base.count()

    inst_query = inst_base
    if cursor:
        try:
            cursor_k, cursor_id = decode_cursor(cursor)
            cursor_dt = datetime.fromisoformat(cursor_k)
            cursor_uuid = uuid.UUID(cursor_id)
            inst_query = inst_query.filter(
                or_(
                    Institution.created_at < cursor_dt,
                    and_(Institution.created_at == cursor_dt, Institution.id < cursor_uuid),
                )
            )
        except Exception as exc:
            raise BadRequestError(f"Invalid cursor: {exc}") from exc
    elif offset > 0:
        inst_query = inst_query.offset(offset)

    inst_items = (
        inst_query.order_by(Institution.created_at.desc(), Institution.id.desc()).limit(limit).all()
    )

    # 5. Serialize entities
    storage = get_storage_backend()
    serialized_persons = [serialize_person(p, storage) for p in person_items]
    serialized_institutions = [serialize_institution(inst) for inst in inst_items]

    return {
        "matched_locations": matched_locations,
        "persons": serialized_persons,
        "institutions": serialized_institutions,
        "groups": [],
        "counts": {
            "locations": len(matched_locations),
            "persons": total_persons,
            "institutions": total_institutions,
            "groups": 0,
        },
    }

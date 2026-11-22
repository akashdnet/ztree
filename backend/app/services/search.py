from typing import Any
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.constants import (
    LOCATION_BEST_MATCH_LEAD,
    LOCATION_BEST_MATCH_MIN_SIM,
    LOCATION_TRIGRAM_THRESHOLD,
)
from app.models.location import Location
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
            candidates.append({
                "id": loc.id,
                "level": loc.level,
                "parent_id": loc.parent_id,
                "name_bn": loc.name_bn,
                "name_en": loc.name_en,
                "similarity": round(sim, 4),
                "match_type": match_type,
            })

    # Sort descending by similarity
    candidates.sort(key=lambda x: x["similarity"], reverse=True)

    if not candidates:
        return []

    top_candidates = candidates[:3]

    # Pruning rule (§9.1): if best >= 0.5 and leads 2nd by >= 0.1 -> use only best
    if len(top_candidates) > 1:
        best_sim = top_candidates[0]["similarity"]
        second_sim = top_candidates[1]["similarity"]
        if best_sim >= LOCATION_BEST_MATCH_MIN_SIM and (best_sim - second_sim) >= LOCATION_BEST_MATCH_LEAD:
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
        child_districts = db.query(Location.id).filter(
            Location.level == "district",
            Location.parent_id.in_(divisions),
        ).all()
        for (d_id,) in child_districts:
            districts.add(d_id)

    # If district, fetch all child upazilas
    if districts:
        child_upazilas = db.query(Location.id).filter(
            Location.level == "upazila",
            Location.parent_id.in_(districts),
        ).all()
        for (u_id,) in child_upazilas:
            upazilas.add(u_id)

    return {
        "divisions": divisions,
        "districts": districts,
        "upazilas": upazilas,
    }

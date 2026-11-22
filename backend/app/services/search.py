import html
import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import and_, func, or_
from sqlalchemy.orm import Session

from app.core.constants import (
    LOCATION_BEST_MATCH_LEAD,
    LOCATION_BEST_MATCH_MIN_SIM,
    LOCATION_TRIGRAM_THRESHOLD,
    OMNI_MAX_SNIPPETS_PER_PERSON,
    OMNI_MENTION_NOTE_CAP,
    OMNI_NAME_TRIGRAM_THRESHOLD,
    OMNI_NOTE_CONTENT_CAP,
    OMNI_RELATION_NOTE_CAP,
    OMNI_SNIPPET_RADIUS_CHARS,
    OMNI_TOP_PERSONS_LIMIT,
    OMNI_WEIGHT_INSTITUTION_NAME,
    OMNI_WEIGHT_LOCATION_NAME,
    OMNI_WEIGHT_MENTION_NOTE,
    OMNI_WEIGHT_NAME_EXACT,
    OMNI_WEIGHT_NAME_SUBSTRING,
    OMNI_WEIGHT_NAME_TRIGRAM,
    OMNI_WEIGHT_NOTE_CONTENT,
    OMNI_WEIGHT_OCCUPATION_ADDRESS,
    OMNI_WEIGHT_PHONE_SUBSTRING,
    OMNI_WEIGHT_RELATION_NOTE,
)
from app.core.errors import BadRequestError
from app.core.pagination import decode_cursor
from app.models.group import FamilyGroup
from app.models.institution import Institution, PersonInstitution
from app.models.location import Location
from app.models.note import Note, NoteMention
from app.models.person import Person
from app.models.relationship import Relationship
from app.schemas.group import GroupResponse
from app.schemas.institution import InstitutionResponse
from app.schemas.person import PersonResponse, PersonSummary
from app.schemas.search import OmniSearchResponse, OmniSearchResultItem, OmniSearchSnippet
from app.services.media import StorageBackend, get_person_photo_urls, get_storage_backend
from app.utils.bn_text import fold, fold_latin, generate_char_trigrams, normalize, search_key
from app.utils.mentions import to_plain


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


def serialize_person_summary(
    person: Person, storage: StorageBackend | None = None
) -> PersonSummary:
    """Serialize Person into minimal PersonSummary with photo URLs (§8.3, §9.2)."""
    storage = storage or get_storage_backend()
    p_url, p_thumb = get_person_photo_urls(person, storage)
    return PersonSummary(
        id=person.id,
        full_name=person.full_name,
        surname=person.surname,
        nickname=person.nickname,
        gender=person.gender,
        occupation=person.occupation,
        is_self=person.is_self,
        photo_key=person.photo_key,
        photo_thumb_key=person.photo_thumb_key,
        photo_url=p_url,
        photo_thumb_url=p_thumb,
    )


def serialize_institution(inst: Institution) -> InstitutionResponse:
    """Serialize Institution model instance to InstitutionResponse."""
    return InstitutionResponse.model_validate(inst)


def serialize_group(group: FamilyGroup) -> GroupResponse:
    """Serialize FamilyGroup model instance to GroupResponse."""
    return GroupResponse.model_validate(group)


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

    group_para_conds = [
        FamilyGroup.para_village.ilike(f"%{k}%"),
        FamilyGroup.para_village.ilike(f"%{query_str}%"),
        func.similarity(FamilyGroup.para_village, query_str) >= 0.45,
        func.similarity(FamilyGroup.para_village, k) >= 0.45,
    ]
    if kl:
        group_para_conds.append(FamilyGroup.para_village.ilike(f"%{kl}%"))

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

    # 5. Build family_groups query
    if all_loc_ids:
        group_loc_conds = [
            FamilyGroup.division_id.in_(all_loc_ids),
            FamilyGroup.district_id.in_(all_loc_ids),
            FamilyGroup.upazila_id.in_(all_loc_ids),
        ]
        group_filter = or_(*group_loc_conds, *group_para_conds)
    else:
        group_filter = or_(*group_para_conds)

    group_base = db.query(FamilyGroup).filter(
        FamilyGroup.deleted_at.is_(None),
        group_filter,
    )
    total_groups = group_base.count()

    group_query = group_base
    if cursor:
        try:
            cursor_k, cursor_id = decode_cursor(cursor)
            cursor_dt = datetime.fromisoformat(cursor_k)
            cursor_uuid = uuid.UUID(cursor_id)
            group_query = group_query.filter(
                or_(
                    FamilyGroup.created_at < cursor_dt,
                    and_(FamilyGroup.created_at == cursor_dt, FamilyGroup.id < cursor_uuid),
                )
            )
        except Exception as exc:
            raise BadRequestError(f"Invalid cursor: {exc}") from exc
    elif offset > 0:
        group_query = group_query.offset(offset)

    group_items = (
        group_query.order_by(FamilyGroup.created_at.desc(), FamilyGroup.id.desc())
        .limit(limit)
        .all()
    )

    # 6. Serialize entities
    storage = get_storage_backend()
    serialized_persons = [serialize_person(p, storage) for p in person_items]
    serialized_institutions = [serialize_institution(inst) for inst in inst_items]
    serialized_groups = [serialize_group(g) for g in group_items]

    return {
        "matched_locations": matched_locations,
        "persons": serialized_persons,
        "institutions": serialized_institutions,
        "groups": serialized_groups,
        "counts": {
            "locations": len(matched_locations),
            "persons": total_persons,
            "institutions": total_institutions,
            "groups": total_groups,
        },
    }


def build_omni_snippet(
    source: str,
    source_id: str,
    raw_text: str | None,
    tokens: list[str],
    radius: int = OMNI_SNIPPET_RADIUS_CHARS,
) -> OmniSearchSnippet | None:
    """Generate an offset-safe, HTML-escaped highlight snippet (§9.2).

    1. Normalize text and convert any mention tokens to plain text.
    2. Use length-preserving fold() so indices map 1:1 onto normalized plain text.
    3. Center a window of ±radius chars around the first match.
    4. HTML-escape all text before wrapping matched terms in <mark>...</mark>.
    """
    if not raw_text or not raw_text.strip():
        return None

    clean_text = normalize(to_plain(raw_text))
    if not clean_text:
        return None

    folded_text = fold(clean_text)

    # Find matches for tokens in folded_text
    matches: list[tuple[int, int]] = []
    for tok in tokens:
        tok_clean = normalize(tok)
        if len(tok_clean) < 2:
            continue
        tok_folded = fold(tok_clean)
        if not tok_folded:
            continue

        start_pos = 0
        while True:
            idx = folded_text.find(tok_folded, start_pos)
            if idx == -1:
                break
            matches.append((idx, idx + len(tok_folded)))
            start_pos = idx + 1

    if not matches:
        return None

    # Sort matches by start position
    matches.sort(key=lambda m: m[0])

    # First match determines the center of the window (§9.2)
    first_start, first_end = matches[0]
    win_start = max(0, first_start - radius)
    win_end = min(len(clean_text), first_end + radius)

    # Filter and clip matches that fall within [win_start, win_end]
    window_matches: list[tuple[int, int]] = []
    for s, e in matches:
        if s >= win_end or e <= win_start:
            continue
        clipped_s = max(s, win_start) - win_start
        clipped_e = min(e, win_end) - win_start
        if clipped_e > clipped_s:
            window_matches.append((clipped_s, clipped_e))

    # Merge overlapping/adjacent intervals in window
    merged_matches: list[tuple[int, int]] = []
    for s, e in window_matches:
        if not merged_matches:
            merged_matches.append((s, e))
        else:
            prev_s, prev_e = merged_matches[-1]
            if s <= prev_e:
                merged_matches[-1] = (prev_s, max(prev_e, e))
            else:
                merged_matches.append((s, e))

    window_text = clean_text[win_start:win_end]

    # Build snippet by escaping slices and wrapping matches in <mark>
    parts = []
    curr = 0
    for s, e in merged_matches:
        if s > curr:
            parts.append(html.escape(window_text[curr:s]))
        parts.append(f"<mark>{html.escape(window_text[s:e])}</mark>")
        curr = e
    if curr < len(window_text):
        parts.append(html.escape(window_text[curr:]))

    prefix = "…" if win_start > 0 else ""
    suffix = "…" if win_end < len(clean_text) else ""
    snippet_content = f"{prefix}{''.join(parts)}{suffix}"

    return OmniSearchSnippet(
        source=source,
        source_id=str(source_id),
        text=snippet_content,
    )


def omni_search(
    q: str,
    db: Session,
    limit: int = OMNI_TOP_PERSONS_LIMIT,
    storage: StorageBackend | None = None,
) -> OmniSearchResponse:
    """Global Omni Search across 8 weighted sources with snippet generation (§9.2).

    1. Tokenize query on whitespace (drop tokens < 2 chars).
    2. Search candidate persons across:
       - Name/surname/nickname: exact (10), substring (6), trigram sim >= 0.4 (4)
       - Phone: substring of digits (8)
       - Occupation / address / para_village: substring (3)
       - Location: resolved division/district/upazila (3)
       - Institution: name of linked institution (2)
       - Notes on person: substring in search_text (2 each, cap 10)
       - Relationship notes / custom_label (1.5 each, cap 6)
       - Notes mentioning the person (1 each, cap 3)
    3. AND intersection across tokens; fallback to OR ranked by number of matched tokens.
    4. Top 50 persons by score with deduplication, total_matches, and up to 3 snippets.
    """
    if not q or not q.strip():
        return OmniSearchResponse(query=q or "", total=0, results=[])

    raw_tokens = q.strip().split()
    tokens = [t for t in raw_tokens if len(t) >= 2]
    if not tokens:
        return OmniSearchResponse(query=q, total=0, results=[])

    storage = storage or get_storage_backend()

    # Cache for Person entities
    persons_cache: dict[uuid.UUID, Person] = {}

    # Track hits per token: token_idx -> dict[person_id, hits_dict]
    token_person_hits: list[dict[uuid.UUID, dict[str, Any]]] = []

    for tok in tokens:
        tok_clean = normalize(tok)
        tok_folded = fold(tok_clean)
        tok_latin = fold_latin(tok_clean)
        tok_digits = "".join(ch for ch in tok_clean if ch.isdigit())

        hits: dict[uuid.UUID, dict[str, Any]] = {}

        def get_or_create_hit(
            p_id: uuid.UUID, target_hits: dict[uuid.UUID, dict[str, Any]]
        ) -> dict[str, Any]:
            if p_id not in target_hits:
                target_hits[p_id] = {
                    "name_score": 0.0,
                    "phone_score": 0.0,
                    "occupation_score": 0.0,
                    "address_score": 0.0,
                    "para_village_score": 0.0,
                    "location_score": 0.0,
                    "institutions": {},  # inst_id -> name
                    "notes": {},  # note_id -> Note
                    "relationships": {},  # rel_id -> Relationship
                    "mentions": {},  # note_id -> Note
                    "fields": set(),
                }
            return target_hits[p_id]

        # 1. Resolve locations
        matched_locs = resolve_locations(tok, db)
        matched_loc_ids = [loc["id"] for loc in matched_locs]
        descendants = get_location_descendant_ids(matched_loc_ids, db)
        all_loc_ids = (
            descendants["divisions"]
            | descendants["districts"]
            | descendants["upazilas"]
            | set(matched_loc_ids)
        )

        # 2. Query Person candidates
        person_conds = [
            Person.search_text.ilike(f"%{tok_folded}%"),
        ]
        if len(tok_clean) >= 3:
            person_conds.append(
                or_(
                    func.similarity(Person.full_name, tok_clean) >= OMNI_NAME_TRIGRAM_THRESHOLD,
                    func.word_similarity(tok_clean, Person.full_name)
                    >= OMNI_NAME_TRIGRAM_THRESHOLD,
                )
            )
            person_conds.append(
                func.similarity(Person.surname, tok_clean) >= OMNI_NAME_TRIGRAM_THRESHOLD
            )
            person_conds.append(
                func.similarity(Person.nickname, tok_clean) >= OMNI_NAME_TRIGRAM_THRESHOLD
            )
        if tok_latin and len(tok_latin) >= 2:
            person_conds.append(Person.full_name.ilike(f"%{tok_latin}%"))
            person_conds.append(Person.surname.ilike(f"%{tok_latin}%"))
            person_conds.append(Person.nickname.ilike(f"%{tok_latin}%"))
        if len(tok_digits) >= 2:
            person_conds.append(func.array_to_string(Person.phones, " ").ilike(f"%{tok_digits}%"))
        if all_loc_ids:
            person_conds.append(Person.division_id.in_(all_loc_ids))
            person_conds.append(Person.district_id.in_(all_loc_ids))
            person_conds.append(Person.upazila_id.in_(all_loc_ids))

        candidate_persons = (
            db.query(Person)
            .filter(
                Person.deleted_at.is_(None),
                or_(*person_conds),
            )
            .all()
        )

        for p in candidate_persons:
            persons_cache[p.id] = p
            hit = get_or_create_hit(p.id, hits)

            # Name evaluation
            fn_folded = fold(p.full_name)
            sn_folded = fold(p.surname or "")
            nn_folded = fold(p.nickname or "")
            fn_latin = fold_latin(p.full_name)
            sn_latin = fold_latin(p.surname or "")
            nn_latin = fold_latin(p.nickname or "")

            is_exact = (
                tok_folded in fn_folded.split()
                or tok_folded in sn_folded.split()
                or tok_folded in nn_folded.split()
                or tok_folded == fn_folded
                or (
                    bool(tok_latin)
                    and (
                        tok_latin in fn_latin.split()
                        or tok_latin in sn_latin.split()
                        or tok_latin in nn_latin.split()
                        or tok_latin == fn_latin
                    )
                )
            )

            is_sub = (
                tok_folded in fn_folded
                or (bool(sn_folded) and tok_folded in sn_folded)
                or (bool(nn_folded) and tok_folded in nn_folded)
                or (
                    bool(tok_latin)
                    and (
                        tok_latin in fn_latin
                        or (bool(sn_latin) and tok_latin in sn_latin)
                        or (bool(nn_latin) and tok_latin in nn_latin)
                    )
                )
            )

            name_words = (
                p.full_name.split() + (p.surname or "").split() + (p.nickname or "").split()
            )
            word_sims = (
                [calculate_jaccard_similarity(tok_clean, w) for w in name_words]
                if name_words
                else [0.0]
            )

            sim_val = max(
                calculate_jaccard_similarity(tok_clean, p.full_name),
                calculate_jaccard_similarity(tok_clean, p.surname or ""),
                calculate_jaccard_similarity(tok_clean, p.nickname or ""),
                *word_sims,
            )
            if tok_latin:
                latin_words = fn_latin.split() + sn_latin.split() + nn_latin.split()
                latin_word_sims = (
                    [calculate_jaccard_similarity(tok_latin, w) for w in latin_words]
                    if latin_words
                    else [0.0]
                )
                sim_val = max(
                    sim_val,
                    calculate_jaccard_similarity(tok_latin, fn_latin),
                    calculate_jaccard_similarity(tok_latin, sn_latin),
                    calculate_jaccard_similarity(tok_latin, nn_latin),
                    *latin_word_sims,
                )

            if is_exact:
                hit["name_score"] = max(hit["name_score"], OMNI_WEIGHT_NAME_EXACT)
                hit["fields"].add("name")
            elif is_sub:
                hit["name_score"] = max(hit["name_score"], OMNI_WEIGHT_NAME_SUBSTRING)
                hit["fields"].add("name")
            elif sim_val >= OMNI_NAME_TRIGRAM_THRESHOLD:
                hit["name_score"] = max(hit["name_score"], OMNI_WEIGHT_NAME_TRIGRAM)
                hit["fields"].add("name")

            # Phone evaluation
            if len(tok_digits) >= 2:
                for ph in p.phones:
                    ph_digits = "".join(ch for ch in ph if ch.isdigit())
                    if tok_digits in ph_digits:
                        hit["phone_score"] = max(hit["phone_score"], OMNI_WEIGHT_PHONE_SUBSTRING)
                        hit["fields"].add("phone")
                        break

            # Occupation / Address / Para_village
            if p.occupation:
                occ_f = fold(p.occupation)
                occ_l = fold_latin(p.occupation)
                if tok_folded in occ_f or (tok_latin and tok_latin in occ_l):
                    hit["occupation_score"] = max(
                        hit["occupation_score"], OMNI_WEIGHT_OCCUPATION_ADDRESS
                    )
                    hit["fields"].add("occupation")

            if p.address_detail:
                addr_f = fold(p.address_detail)
                addr_l = fold_latin(p.address_detail)
                if tok_folded in addr_f or (tok_latin and tok_latin in addr_l):
                    hit["address_score"] = max(hit["address_score"], OMNI_WEIGHT_OCCUPATION_ADDRESS)
                    hit["fields"].add("address")

            if p.para_village:
                para_f = fold(p.para_village)
                para_l = fold_latin(p.para_village)
                if tok_folded in para_f or (tok_latin and tok_latin in para_l):
                    hit["para_village_score"] = max(
                        hit["para_village_score"], OMNI_WEIGHT_OCCUPATION_ADDRESS
                    )
                    hit["fields"].add("para_village")

            # Location match
            if all_loc_ids and (
                p.division_id in all_loc_ids
                or p.district_id in all_loc_ids
                or p.upazila_id in all_loc_ids
            ):
                hit["location_score"] = max(hit["location_score"], OMNI_WEIGHT_LOCATION_NAME)
                hit["fields"].add("location")

        # 3. Institution links
        inst_conds = [
            Institution.search_text.ilike(f"%{tok_folded}%"),
            Institution.name.ilike(f"%{tok_clean}%"),
        ]
        if tok_latin and len(tok_latin) >= 2:
            inst_conds.append(Institution.name_en.ilike(f"%{tok_latin}%"))

        inst_rows = (
            db.query(PersonInstitution.person_id, Institution.id, Institution.name)
            .join(Institution, PersonInstitution.institution_id == Institution.id)
            .filter(
                PersonInstitution.deleted_at.is_(None),
                Institution.deleted_at.is_(None),
                or_(*inst_conds),
            )
            .all()
        )
        for p_id, i_id, i_name in inst_rows:
            h = get_or_create_hit(p_id, hits)
            h["institutions"][i_id] = i_name
            h["fields"].add("institution")

        # 4. Notes on person
        note_conds = [
            Note.search_text.ilike(f"%{tok_folded}%"),
            Note.body.ilike(f"%{tok_clean}%"),
        ]
        if tok_latin and len(tok_latin) >= 2:
            note_conds.append(Note.body.ilike(f"%{tok_latin}%"))

        note_rows = (
            db.query(Note)
            .filter(
                Note.deleted_at.is_(None),
                Note.person_id.isnot(None),
                or_(*note_conds),
            )
            .all()
        )
        for n in note_rows:
            h = get_or_create_hit(n.person_id, hits)
            h["notes"][n.id] = n
            h["fields"].add("note")

        # 5. Relationship notes / custom_label
        rel_conds = [
            Relationship.search_text.ilike(f"%{tok_folded}%"),
            Relationship.custom_label.ilike(f"%{tok_clean}%"),
            Relationship.note.ilike(f"%{tok_clean}%"),
        ]
        if tok_latin and len(tok_latin) >= 2:
            rel_conds.append(Relationship.custom_label.ilike(f"%{tok_latin}%"))
            rel_conds.append(Relationship.note.ilike(f"%{tok_latin}%"))

        rel_rows = (
            db.query(Relationship)
            .filter(
                Relationship.deleted_at.is_(None),
                or_(*rel_conds),
            )
            .all()
        )
        for r in rel_rows:
            h_a = get_or_create_hit(r.person_a_id, hits)
            h_a["relationships"][r.id] = r
            h_a["fields"].add("relationship_note")

            h_b = get_or_create_hit(r.person_b_id, hits)
            h_b["relationships"][r.id] = r
            h_b["fields"].add("relationship_note")

        # 6. Mention notes
        mention_rows = (
            db.query(NoteMention.person_id, Note)
            .join(Note, NoteMention.note_id == Note.id)
            .filter(
                Note.deleted_at.is_(None),
                or_(*note_conds),
            )
            .all()
        )
        for p_id, n in mention_rows:
            if n.person_id != p_id:
                h = get_or_create_hit(p_id, hits)
                h["mentions"][n.id] = n
                h["fields"].add("mention_note")

        # Filter out hits that have no matching fields
        active_hits = {p_id: h for p_id, h in hits.items() if h["fields"]}
        token_person_hits.append(active_hits)

    # Load any missing Person records
    all_discovered_ids = set()
    for th in token_person_hits:
        all_discovered_ids.update(th.keys())

    missing_ids = all_discovered_ids - set(persons_cache.keys())
    if missing_ids:
        loaded = (
            db.query(Person).filter(Person.id.in_(missing_ids), Person.deleted_at.is_(None)).all()
        )
        for p in loaded:
            persons_cache[p.id] = p

    # Filter out persons that don't exist in persons_cache (e.g. soft-deleted)
    valid_token_hits = []
    for th in token_person_hits:
        valid_hits = {p_id: h for p_id, h in th.items() if p_id in persons_cache}
        valid_token_hits.append(valid_hits)

    # Compute AND intersection vs OR fallback
    token_id_sets = [set(vh.keys()) for vh in valid_token_hits]
    intersection_ids = set.intersection(*token_id_sets) if token_id_sets else set()

    if intersection_ids:
        candidate_ids = intersection_ids
        is_and = True
    else:
        candidate_ids = set.union(*token_id_sets) if token_id_sets else set()
        is_and = False

    if not candidate_ids:
        return OmniSearchResponse(query=q, total=0, results=[])

    # Aggregate scores, total_matches, matched_fields, and items per candidate
    person_scores: dict[uuid.UUID, float] = {}
    person_total_matches: dict[uuid.UUID, int] = {}
    person_matched_fields: dict[uuid.UUID, list[str]] = {}
    person_token_count: dict[uuid.UUID, int] = {}
    person_notes: dict[uuid.UUID, dict[uuid.UUID, Note]] = {}
    person_rels: dict[uuid.UUID, dict[uuid.UUID, Relationship]] = {}
    person_mentions: dict[uuid.UUID, dict[uuid.UUID, Note]] = {}

    for p_id in candidate_ids:
        matched_tokens_cnt = sum(1 for s in token_id_sets if p_id in s)
        person_token_count[p_id] = matched_tokens_cnt

        all_fields = set()
        score = 0.0
        total_matches = 0

        # Unique items across all tokens
        u_notes: dict[uuid.UUID, Note] = {}
        u_rels: dict[uuid.UUID, Relationship] = {}
        u_mentions: dict[uuid.UUID, Note] = {}
        u_insts: dict[uuid.UUID, str] = {}

        name_scores = []
        phone_scores = []
        occ_scores = []
        addr_scores = []
        para_scores = []
        loc_scores = []

        for th in valid_token_hits:
            if p_id not in th:
                continue
            h = th[p_id]
            all_fields.update(h["fields"])

            if h["name_score"] > 0:
                name_scores.append(h["name_score"])
            if h["phone_score"] > 0:
                phone_scores.append(h["phone_score"])
            if h["occupation_score"] > 0:
                occ_scores.append(h["occupation_score"])
            if h["address_score"] > 0:
                addr_scores.append(h["address_score"])
            if h["para_village_score"] > 0:
                para_scores.append(h["para_village_score"])
            if h["location_score"] > 0:
                loc_scores.append(h["location_score"])

            u_notes.update(h["notes"])
            u_rels.update(h["relationships"])
            u_mentions.update(h["mentions"])
            u_insts.update(h["institutions"])

        # Name
        if name_scores:
            score += sum(name_scores)
            total_matches += len(name_scores)

        # Phone
        if phone_scores:
            score += sum(phone_scores)
            total_matches += len(phone_scores)

        # Occupation
        if occ_scores:
            score += sum(occ_scores)
            total_matches += len(occ_scores)

        # Address
        if addr_scores:
            score += sum(addr_scores)
            total_matches += len(addr_scores)

        # Para/Village
        if para_scores:
            score += sum(para_scores)
            total_matches += len(para_scores)

        # Location
        if loc_scores:
            score += sum(loc_scores)
            total_matches += len(loc_scores)

        # Institution
        if u_insts:
            score += len(u_insts) * OMNI_WEIGHT_INSTITUTION_NAME
            total_matches += len(u_insts)

        # Notes on person
        if u_notes:
            score += min(len(u_notes) * OMNI_WEIGHT_NOTE_CONTENT, OMNI_NOTE_CONTENT_CAP)
            total_matches += len(u_notes)

        # Relationships
        if u_rels:
            score += min(len(u_rels) * OMNI_WEIGHT_RELATION_NOTE, OMNI_RELATION_NOTE_CAP)
            total_matches += len(u_rels)

        # Mentions
        if u_mentions:
            score += min(len(u_mentions) * OMNI_WEIGHT_MENTION_NOTE, OMNI_MENTION_NOTE_CAP)
            total_matches += len(u_mentions)

        person_scores[p_id] = round(score, 2)
        person_total_matches[p_id] = total_matches
        # Maintain stable, deterministic field ordering
        preferred_field_order = [
            "name",
            "phone",
            "occupation",
            "address",
            "para_village",
            "location",
            "institution",
            "note",
            "relationship_note",
            "mention_note",
        ]
        person_matched_fields[p_id] = [f for f in preferred_field_order if f in all_fields]
        person_notes[p_id] = u_notes
        person_rels[p_id] = u_rels
        person_mentions[p_id] = u_mentions

    # Sort candidates
    if is_and:
        sorted_ids = sorted(
            candidate_ids,
            key=lambda pid: (person_scores[pid], person_total_matches[pid]),
            reverse=True,
        )
    else:
        sorted_ids = sorted(
            candidate_ids,
            key=lambda pid: (
                person_token_count[pid],
                person_scores[pid],
                person_total_matches[pid],
            ),
            reverse=True,
        )

    # Build results for top limit candidates
    results: list[OmniSearchResultItem] = []
    for pid in sorted_ids[:limit]:
        p = persons_cache[pid]
        snippets: list[OmniSearchSnippet] = []

        # 1. Notes snippets
        for _n_id, n in person_notes[pid].items():
            snip = build_omni_snippet("note", str(n.id), n.body, tokens)
            if snip:
                snippets.append(snip)
            if len(snippets) >= OMNI_MAX_SNIPPETS_PER_PERSON:
                break

        # 2. Relationship snippets
        if len(snippets) < OMNI_MAX_SNIPPETS_PER_PERSON:
            for _r_id, r in person_rels[pid].items():
                txt = " ".join(filter(None, [r.custom_label, r.note]))
                snip = build_omni_snippet("relationship_note", str(r.id), txt, tokens)
                if snip:
                    snippets.append(snip)
                if len(snippets) >= OMNI_MAX_SNIPPETS_PER_PERSON:
                    break

        # 3. Mention snippets
        if len(snippets) < OMNI_MAX_SNIPPETS_PER_PERSON:
            for _m_id, m in person_mentions[pid].items():
                snip = build_omni_snippet("mention_note", str(m.id), m.body, tokens)
                if snip:
                    snippets.append(snip)
                if len(snippets) >= OMNI_MAX_SNIPPETS_PER_PERSON:
                    break

        # 4. Other fields snippets (address, occupation, name, phone)
        if len(snippets) < OMNI_MAX_SNIPPETS_PER_PERSON:
            m_fields = person_matched_fields[pid]
            for fld, val in [
                ("address", p.address_detail),
                ("para_village", p.para_village),
                ("occupation", p.occupation),
                ("name", p.full_name),
            ]:
                if fld in m_fields and val:
                    snip = build_omni_snippet(fld, str(p.id), val, tokens)
                    if snip:
                        snippets.append(snip)
                    if len(snippets) >= OMNI_MAX_SNIPPETS_PER_PERSON:
                        break

            if len(snippets) < OMNI_MAX_SNIPPETS_PER_PERSON and "phone" in m_fields:
                for ph in p.phones:
                    snip = build_omni_snippet("phone", str(p.id), ph, tokens)
                    if snip:
                        snippets.append(snip)
                    if len(snippets) >= OMNI_MAX_SNIPPETS_PER_PERSON:
                        break

        results.append(
            OmniSearchResultItem(
                person=serialize_person_summary(p, storage),
                score=person_scores[pid],
                total_matches=person_total_matches[pid],
                matched_fields=person_matched_fields[pid],
                snippets=snippets[:OMNI_MAX_SNIPPETS_PER_PERSON],
            )
        )

    return OmniSearchResponse(
        query=q,
        total=len(candidate_ids),
        results=results,
    )

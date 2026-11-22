from typing import Any

from sqlalchemy.orm import Session

from app.core.constants import (
    DUP_BIRTH_YEAR_MAX_DIFF,
    DUP_MAX_CANDIDATES,
    DUP_NAME_SIM_THRESHOLD,
    DUP_OVERALL_SCORE_THRESHOLD,
    DUP_WEIGHT_AGE,
    DUP_WEIGHT_NAME,
    DUP_WEIGHT_UPAZILA,
    DUP_WEIGHT_VILLAGE,
)
from app.models.person import Person
from app.schemas.person import DuplicateCandidate, DuplicateCheckRequest, PersonResponse
from app.services.search import calculate_jaccard_similarity
from app.utils.bn_text import fold
from app.utils.phone import normalize_phones


def check_duplicates(
    data: DuplicateCheckRequest,
    db: Session,
    exclude_person_id: Any | None = None,
) -> list[DuplicateCandidate]:
    """Advisory duplicate detection algorithm (§8.2).

    Returns up to 5 candidates scoring >= 0.55.
    """
    normalized_input_phones = set(normalize_phones(data.phones))
    folded_input_name = fold(data.full_name)
    folded_input_village = fold(data.para_village) if data.para_village else ""

    candidates = []

    # Query active persons
    query = db.query(Person).filter(Person.deleted_at.is_(None))
    if exclude_person_id:
        query = query.filter(Person.id != exclude_person_id)

    persons = query.all()

    for p in persons:
        score = 0.0
        reasons = []

        # 1. Phone match -> score 1.0
        p_phones = set(p.phones or [])
        common_phones = normalized_input_phones & p_phones
        if common_phones:
            score = 1.0
            reasons.append(
                {
                    "code": "phone",
                    "label": "একই ফোন নম্বর",
                    "evidence": list(common_phones),
                }
            )
            candidates.append((score, reasons, p))
            continue

        # 2. Name similarity
        p_name_folded = fold(p.full_name)
        # Use trigram similarity between folded names
        name_sim = calculate_jaccard_similarity(folded_input_name, p_name_folded)

        if name_sim < DUP_NAME_SIM_THRESHOLD:
            continue

        reasons.append(
            {
                "code": "name_similarity",
                "label": "নামের মিল",
                "weight": round(name_sim, 2),
            }
        )
        score += DUP_WEIGHT_NAME * name_sim

        # 3. Location (same upazila)
        if data.upazila_id and p.upazila_id and data.upazila_id == p.upazila_id:
            score += DUP_WEIGHT_UPAZILA
            reasons.append(
                {
                    "code": "same_upazila",
                    "label": "একই উপজেলা",
                }
            )

        # 4. Same para/village folded
        if folded_input_village and p.para_village:
            p_village_folded = fold(p.para_village)
            if folded_input_village == p_village_folded or folded_input_village in p_village_folded:
                score += DUP_WEIGHT_VILLAGE
                reasons.append(
                    {
                        "code": "same_para_village",
                        "label": "একই পাড়া/গ্রাম",
                    }
                )

        # 5. Birth year diff <= 3
        if data.birth_year and p.birth_year:
            if abs(data.birth_year - p.birth_year) <= DUP_BIRTH_YEAR_MAX_DIFF:
                score += DUP_WEIGHT_AGE
                reasons.append(
                    {
                        "code": "same_age_cohort",
                        "label": "বয়সের ব্যবধান ≤ ৩ বছর",
                    }
                )

        if score >= DUP_OVERALL_SCORE_THRESHOLD:
            candidates.append((round(score, 3), reasons, p))

    # Sort descending by score
    candidates.sort(key=lambda x: x[0], reverse=True)

    results = []
    for sc, reas, pers in candidates[:DUP_MAX_CANDIDATES]:
        results.append(
            DuplicateCandidate(
                person=PersonResponse.model_validate(pers),
                score=sc,
                reasons=reas,
            )
        )
    return results

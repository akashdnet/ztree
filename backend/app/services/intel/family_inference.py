"""Logical family inference rule engine (§11.3).

Infers missing kinship edges (e.g. sibling, grandparent, uncle/aunt, cousin)
from 2-edge paths (A -t1-> B -t2-> C) using base confidences and Noisy-OR aggregation.
Includes Bengali and English cultural label resolution for paternal/maternal relatives.
"""

from typing import Any
import uuid

from sqlalchemy.orm import Session

from app.core.constants import (
    FAMILY_INF_CONFIDENCE_THRESHOLD,
    FAMILY_INF_PREMISE_ACTIVE,
    FAMILY_INF_PREMISE_STRAINED,
)
from app.graph.store import GraphStore, get_graph
from app.models.person import Person
from app.schemas.suggestion import SuggestionEnvelope, SuggestionReason
from app.services.intel.dismissals import get_dismissed_keys
from app.services.media import get_storage_backend


# Rules Table (§11.3): (t1, t2) -> (inferred_type, base_conf)
FAMILY_INFERENCE_RULES: dict[tuple[str, str], tuple[str, float]] = {
    ("child", "parent"): ("sibling", 0.90),
    ("parent", "parent"): ("grandparent", 0.95),
    ("child", "child"): ("grandchild", 0.95),
    ("sibling", "parent"): ("uncle_aunt", 0.90),
    ("child", "sibling"): ("nephew_niece", 0.90),
    ("sibling", "sibling"): ("sibling", 0.80),
    ("parent", "sibling"): ("parent", 0.60),
    ("sibling", "child"): ("child", 0.60),
    ("spouse", "parent"): ("parent", 0.70),
    ("parent", "spouse"): ("parent_in_law", 0.90),
    ("spouse", "sibling"): ("sibling_in_law", 0.85),
    ("sibling", "spouse"): ("sibling_in_law", 0.85),
    ("child", "spouse"): ("parent", 0.60),
    ("parent", "child"): ("spouse", 0.50),
    ("child", "uncle_aunt"): ("cousin", 0.90),
}


def _resolve_uncle_aunt_label(
    subject_gender: str,
    intermediate_gender: str,
) -> tuple[str, str]:
    """Resolve specific Bengali & English label for uncle/aunt based on lineage (§11.3)."""
    # intermediate_gender (B, the parent): male -> paternal, female -> maternal
    # subject_gender (A, the uncle/aunt): male / female
    if intermediate_gender == "male":
        # Paternal
        if subject_gender == "male":
            return ("চাচা", "Paternal Uncle")
        elif subject_gender == "female":
            return ("ফুফু", "Paternal Aunt")
        return ("চাচা/ফুফু", "Paternal Uncle/Aunt")
    elif intermediate_gender == "female":
        # Maternal
        if subject_gender == "male":
            return ("মামা", "Maternal Uncle")
        elif subject_gender == "female":
            return ("খালা", "Maternal Aunt")
        return ("মামা/খালা", "Maternal Uncle/Aunt")

    return ("চাচা/মামা/খালা/ফুফু", "Uncle/Aunt")


def infer_family_relationships(
    person_id: uuid.UUID,
    db: Session,
    store: GraphStore | None = None,
) -> list[SuggestionEnvelope]:
    """Infer family links for `person_id` using 2-hop compositional rules (§11.3)."""
    if store is None:
        store = get_graph(db)

    subject = (
        db.query(Person)
        .filter(Person.id == person_id, Person.deleted_at.is_(None))
        .first()
    )
    if not subject:
        return []

    subject_id_str = str(person_id)

    # All existing family edges from subject
    existing_family_targets = {
        e.target_id
        for e in store.get_neighbors(subject_id_str)
        if e.category == "family" and e.status != "ended"
    }
    existing_family_targets.add(subject_id_str)

    # Dismissed keys
    dismissed_keys = get_dismissed_keys("family_inference", db)

    # 1. Traverse 2-edge paths: Subject (A) -t1-> B -t2-> C
    # Derivations map: (target_id, inferred_type) -> list of derivation dicts
    derivations: dict[tuple[str, str], list[dict[str, Any]]] = {}

    first_hop_edges = [
        e
        for e in store.get_neighbors(subject_id_str)
        if e.category == "family" and e.status in ("active", "strained")
    ]

    for e1 in first_hop_edges:
        b_id = e1.target_id
        t1 = e1.type_code
        factor1 = (
            FAMILY_INF_PREMISE_ACTIVE
            if e1.status == "active"
            else FAMILY_INF_PREMISE_STRAINED
        )

        second_hop_edges = [
            e
            for e in store.get_neighbors(b_id)
            if e.category == "family"
            and e.status in ("active", "strained")
            and e.target_id != subject_id_str
        ]

        for e2 in second_hop_edges:
            c_id = e2.target_id
            # If family edge already exists between A and C, skip
            if c_id in existing_family_targets:
                continue

            t2 = e2.type_code
            rule = FAMILY_INFERENCE_RULES.get((t1, t2))
            if not rule:
                continue

            inferred_type, base_conf = rule
            factor2 = (
                FAMILY_INF_PREMISE_ACTIVE
                if e2.status == "active"
                else FAMILY_INF_PREMISE_STRAINED
            )

            path_conf = base_conf * factor1 * factor2

            key = (c_id, inferred_type)
            if key not in derivations:
                derivations[key] = []

            derivations[key].append(
                {
                    "intermediate_id": b_id,
                    "t1": t1,
                    "t2": t2,
                    "e1_status": e1.status,
                    "e2_status": e2.status,
                    "e1_rel_id": getattr(e1, "rel_id", None),
                    "e2_rel_id": getattr(e2, "rel_id", None),
                    "path_conf": path_conf,
                }
            )

    if not derivations:
        return []

    # Pre-fetch candidate persons and intermediate persons
    candidate_c_ids = [uuid.UUID(k[0]) for k in derivations.keys()]
    all_b_ids = {
        uuid.UUID(d["intermediate_id"])
        for d_list in derivations.values()
        for d in d_list
    }

    person_rows = (
        db.query(Person)
        .filter(
            Person.id.in_(list(set(candidate_c_ids).union(all_b_ids))),
            Person.deleted_at.is_(None),
        )
        .all()
    )
    person_map = {str(p.id): p for p in person_rows}

    storage = get_storage_backend()
    s_thumb = (
        storage.get_url(subject.photo_thumb_key)
        if subject.photo_thumb_key
        else None
    )

    results: list[tuple[float, SuggestionEnvelope]] = []

    for (c_id, inferred_type), paths in derivations.items():
        cand = person_map.get(c_id)
        if not cand:
            continue

        det_key = f"family_inference:{min(subject_id_str, c_id)}:{max(subject_id_str, c_id)}:{inferred_type}"
        if det_key in dismissed_keys:
            continue

        # Noisy-OR combination: 1 - prod(1 - conf_i)
        prod = 1.0
        for p in paths:
            prod *= 1.0 - p["path_conf"]
        combined_conf = round(1.0 - prod, 2)

        if combined_conf < FAMILY_INF_CONFIDENCE_THRESHOLD:
            continue

        # Build evidence and reasons
        reasons: list[SuggestionReason] = []
        for p in paths:
            b_person = person_map.get(p["intermediate_id"])
            b_name = b_person.full_name if b_person else "পারিবারিক সংযোগকারী"
            b_gender = b_person.gender if b_person else "unknown"

            # Check if specific uncle/aunt label applies
            label_bn = f"{b_name}-এর মাধ্যমে {inferred_type}"
            label_en = f"Inferred {inferred_type} via {b_name}"

            if inferred_type == "uncle_aunt":
                lbl_bn, lbl_en = _resolve_uncle_aunt_label(
                    subject_gender=subject.gender,
                    intermediate_gender=b_gender,
                )
                label_bn = f"{b_name}-এর মাধ্যমে সম্ভবত {lbl_bn}"
                label_en = f"Likely {lbl_en} via {b_name}"

            reasons.append(
                SuggestionReason(
                    code=f"path_{p['t1']}_{p['t2']}",
                    label_bn=label_bn,
                    label_en=label_en,
                    weight=round(p["path_conf"], 2),
                    evidence={
                        "intermediate_id": p["intermediate_id"],
                        "intermediate_name": b_name,
                        "path_types": f"{p['t1']} -> {p['t2']}",
                        "e1_rel_id": p["e1_rel_id"],
                        "e2_rel_id": p["e2_rel_id"],
                    },
                )
            )

        c_thumb = (
            storage.get_url(cand.photo_thumb_key) if cand.photo_thumb_key else None
        )

        envelope = SuggestionEnvelope(
            key=det_key,
            kind="family_inference",
            score=round(combined_conf * 10, 1),
            confidence=combined_conf,
            subject={
                "id": str(subject.id),
                "full_name": subject.full_name,
                "photo_thumb_url": s_thumb,
            },
            candidate={
                "id": str(cand.id),
                "full_name": cand.full_name,
                "occupation": cand.occupation,
                "photo_thumb_url": c_thumb,
                "inferred_role": inferred_type,
            },
            reasons=reasons,
            dismissible=True,
        )
        results.append((combined_conf, envelope))

    results.sort(key=lambda x: x[0], reverse=True)
    return [r[1] for r in results]

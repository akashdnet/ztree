"""Duplicate finder and transactional profile merge service (§12.2.4)."""

from datetime import UTC, datetime
import re
import uuid
from typing import Any

from fastapi import HTTPException
from sqlalchemy import and_, or_
from sqlalchemy.orm import Session

from app.core.constants import DUP_NAME_SIM_THRESHOLD
from app.graph.store import GraphStore
from app.models.group import GroupMember
from app.models.institution import PersonInstitution
from app.models.note import Note, NoteMention
from app.models.person import Person
from app.models.relationship import Relationship
from app.schemas.intel import (
    DuplicateCandidatePair,
    DuplicateCandidatesResponse,
    DuplicatePairReason,
    MergeResponse,
)
from app.services.intel.helpers import build_person_info
from app.services.persons import build_search_text
from app.services.search import calculate_jaccard_similarity
from app.utils.bn_text import fold
from app.utils.phone import normalize_phones


def find_duplicate_candidates(
    db: Session,
    store: GraphStore,
) -> DuplicateCandidatesResponse:
    """Find pairs of potential duplicate persons (§12.2.4).

    Matches pairs with:
    1. Equal phone (non-empty intersection), OR
    2. name_sim >= 0.8 AND (same upazila or same para_village).
    """
    persons = (
        db.query(Person)
        .filter(Person.deleted_at.is_(None), Person.merged_into_id.is_(None))
        .all()
    )

    candidates: list[DuplicateCandidatePair] = []
    n = len(persons)

    for i in range(n):
        p1 = persons[i]
        p1_phones = set(p1.phones) if p1.phones else set()
        p1_folded_name = fold(p1.full_name)

        for j in range(i + 1, n):
            p2 = persons[j]
            p2_phones = set(p2.phones) if p2.phones else set()

            reasons: list[DuplicatePairReason] = []
            score = 0.0

            # 1. Phone match
            shared_phones = p1_phones.intersection(p2_phones)
            if shared_phones:
                reasons.append(
                    DuplicatePairReason(
                        code="equal_phone",
                        label="একই ফোন নম্বর",
                        detail=f"Shared phone(s): {', '.join(shared_phones)}",
                    )
                )
                score = max(score, 0.95)

            # 2. Name similarity + Location match
            p2_folded_name = fold(p2.full_name)
            name_sim = calculate_jaccard_similarity(p1_folded_name, p2_folded_name)

            loc_match = False
            if p1.upazila_id and p2.upazila_id and p1.upazila_id == p2.upazila_id:
                loc_match = True
                reasons.append(
                    DuplicatePairReason(
                        code="same_upazila",
                        label="একই উপজেলা",
                        detail=f"Upazila ID: {p1.upazila_id}",
                    )
                )

            if (
                p1.para_village
                and p2.para_village
                and fold(p1.para_village) == fold(p2.para_village)
            ):
                loc_match = True
                reasons.append(
                    DuplicatePairReason(
                        code="same_para_village",
                        label="একই গ্রাম/পাড়া",
                        detail=p1.para_village,
                    )
                )

            if name_sim >= 0.80 and loc_match:
                reasons.append(
                    DuplicatePairReason(
                        code="high_name_similarity",
                        label="নামের উচ্চ সাদৃশ্য",
                        detail=f"{round(name_sim * 100)}% match",
                    )
                )
                loc_score = 0.70 + 0.30 * name_sim
                score = max(score, loc_score)

            if reasons and score > 0.0:
                p_a, p_b = (p1, p2) if p1.id < p2.id else (p2, p1)
                candidates.append(
                    DuplicateCandidatePair(
                        key=f"duplicate:{p_a.id}:{p_b.id}",
                        person_a=build_person_info(str(p_a.id), store, {str(p_a.id): p_a}),
                        person_b=build_person_info(str(p_b.id), store, {str(p_b.id): p_b}),
                        score=round(score, 4),
                        reasons=reasons,
                    )
                )

    candidates.sort(key=lambda c: -c.score)
    return DuplicateCandidatesResponse(items=candidates, total=len(candidates))


def merge_persons(
    primary_id: uuid.UUID,
    secondary_id: uuid.UUID,
    db: Session,
    store: GraphStore,
) -> MergeResponse:
    """Merge secondary person into primary person inside a single database transaction (§12.2.4)."""
    if primary_id == secondary_id:
        raise HTTPException(status_code=400, detail="Cannot merge person into themselves")

    primary = (
        db.query(Person)
        .filter(Person.id == primary_id, Person.deleted_at.is_(None))
        .first()
    )
    secondary = (
        db.query(Person)
        .filter(Person.id == secondary_id, Person.deleted_at.is_(None))
        .first()
    )

    if not primary:
        raise HTTPException(status_code=404, detail="Primary person not found")
    if not secondary:
        raise HTTPException(status_code=404, detail="Secondary person not found")

    if primary.merged_into_id:
        raise HTTPException(status_code=400, detail="Primary person is already merged")
    if secondary.merged_into_id:
        raise HTTPException(status_code=400, detail="Secondary person is already merged")

    if secondary.is_self:
        raise HTTPException(
            status_code=422,
            detail="Cannot merge Ego node into another person. Transfer Ego status first.",
        )

    now = datetime.now(UTC)

    # 1. Profile field merging: Union phones & fill non-empty attributes
    merged_phones = list(
        dict.fromkeys(
            normalize_phones(list(set((primary.phones or []) + (secondary.phones or []))))
        )
    )
    primary.phones = merged_phones

    if not primary.occupation and secondary.occupation:
        primary.occupation = secondary.occupation
    if not primary.address_detail and secondary.address_detail:
        primary.address_detail = secondary.address_detail
    if not primary.division_id and secondary.division_id:
        primary.division_id = secondary.division_id
        primary.district_id = secondary.district_id
        primary.upazila_id = secondary.upazila_id
        primary.para_village = secondary.para_village
    if not primary.birth_year and secondary.birth_year:
        primary.birth_year = secondary.birth_year
    if (not primary.gender or primary.gender == "unknown") and secondary.gender != "unknown":
        primary.gender = secondary.gender
    if not primary.photo_key and secondary.photo_key:
        primary.photo_key = secondary.photo_key
        primary.photo_thumb_key = secondary.photo_thumb_key
    if not primary.nickname and secondary.nickname:
        primary.nickname = secondary.nickname
    if not primary.surname and secondary.surname:
        primary.surname = secondary.surname

    primary.search_text = build_search_text(
        primary.full_name,
        primary.surname,
        primary.nickname,
        primary.occupation,
        primary.address_detail,
        primary.para_village,
    )
    primary.updated_at = now

    # 2. Re-point relationships
    secondary_rels = (
        db.query(Relationship)
        .filter(
            or_(
                Relationship.person_a_id == secondary.id,
                Relationship.person_b_id == secondary.id,
            ),
            Relationship.deleted_at.is_(None),
        )
        .all()
    )

    for rel in secondary_rels:
        other_id = rel.person_b_id if rel.person_a_id == secondary.id else rel.person_a_id

        # Self-loop with primary
        if other_id == primary.id:
            rel.deleted_at = now
            continue

        new_a, new_b = (primary.id, other_id) if primary.id < other_id else (other_id, primary.id)

        # Check existing relationship with primary
        existing_rel = (
            db.query(Relationship)
            .filter(
                Relationship.person_a_id == new_a,
                Relationship.person_b_id == new_b,
                Relationship.type_code == rel.type_code,
                Relationship.deleted_at.is_(None),
            )
            .first()
        )

        if existing_rel:
            # Keep higher strength & concatenate notes
            existing_rel.strength = max(existing_rel.strength, rel.strength)
            if rel.note:
                existing_rel.note = (
                    f"{existing_rel.note}\n{rel.note}" if existing_rel.note else rel.note
                )
            existing_rel.updated_at = now
            rel.deleted_at = now
        else:
            rel.person_a_id = new_a
            rel.person_b_id = new_b
            rel.updated_at = now

    # 3. Direct notes
    secondary_notes = (
        db.query(Note)
        .filter(Note.person_id == secondary.id, Note.deleted_at.is_(None))
        .all()
    )
    for n in secondary_notes:
        n.person_id = primary.id
        n.updated_at = now

    # 4. Note mentions
    secondary_mentions = (
        db.query(NoteMention)
        .filter(NoteMention.person_id == secondary.id)
        .all()
    )
    for nm in secondary_mentions:
        existing_nm = (
            db.query(NoteMention)
            .filter(
                NoteMention.note_id == nm.note_id,
                NoteMention.person_id == primary.id,
            )
            .first()
        )
        if existing_nm:
            db.delete(nm)
        else:
            nm.person_id = primary.id

    # Rewrite mention tokens in note body (e.g. @[Name](uuid))
    sec_id_str = str(secondary.id)
    prim_id_str = str(primary.id)
    notes_to_rewrite = (
        db.query(Note)
        .filter(
            Note.body.contains(sec_id_str),
            Note.deleted_at.is_(None),
        )
        .all()
    )
    for n in notes_to_rewrite:
        n.body = n.body.replace(sec_id_str, prim_id_str)
        n.updated_at = now

    # 5. Group memberships (respect unique-per-tree constraint)
    secondary_memberships = (
        db.query(GroupMember)
        .filter(GroupMember.person_id == secondary.id, GroupMember.deleted_at.is_(None))
        .all()
    )
    for gm in secondary_memberships:
        existing_gm = (
            db.query(GroupMember)
            .filter(
                GroupMember.root_group_id == gm.root_group_id,
                GroupMember.person_id == primary.id,
                GroupMember.deleted_at.is_(None),
            )
            .first()
        )
        if existing_gm:
            gm.deleted_at = now
        else:
            gm.person_id = primary.id
            gm.updated_at = now

    # 6. Institution links
    secondary_insts = (
        db.query(PersonInstitution)
        .filter(
            PersonInstitution.person_id == secondary.id,
            PersonInstitution.deleted_at.is_(None),
        )
        .all()
    )
    for pi in secondary_insts:
        existing_pi = (
            db.query(PersonInstitution)
            .filter(
                PersonInstitution.institution_id == pi.institution_id,
                PersonInstitution.person_id == primary.id,
                PersonInstitution.deleted_at.is_(None),
            )
            .first()
        )
        if existing_pi:
            pi.deleted_at = now
        else:
            pi.person_id = primary.id
            pi.updated_at = now

    # 7. Finalize secondary soft-delete and mark merged
    secondary.merged_into_id = primary.id
    secondary.deleted_at = now
    secondary.updated_at = now

    db.commit()

    # Invalidate GraphStore
    store._version = -1
    store._last_check = 0.0

    return MergeResponse(
        primary_id=primary.id,
        secondary_id=secondary.id,
        status="merged",
        message=f"Merged {secondary.full_name} into {primary.full_name} successfully.",
    )

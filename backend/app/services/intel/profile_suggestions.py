"""Profile auto-suggestion engine (§11.1).

Scores candidate connections based on location hierarchy, mutual graph neighbors
(Adamic-Adar), shared institutions, family tree membership, and note co-mentions.
"""

import uuid
from typing import Any

from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.core.constants import (
    SUGG_CANDIDATE_POOL_LIMIT,
    SUGG_CO_MENTION_CAP,
    SUGG_CO_MENTION_WEIGHT,
    SUGG_INSTITUTION_OVERLAP_YEARS,
    SUGG_MIN_THRESHOLD,
    SUGG_MUTUAL_AA_FACTOR,
    SUGG_MUTUAL_AA_MAX,
    SUGG_SAME_DESIGNATION_ANY,
    SUGG_SAME_DESIGNATION_SAME_INST,
    SUGG_SAME_DISTRICT,
    SUGG_SAME_FAMILY_TREE,
    SUGG_SAME_INSTITUTION_CURRENT,
    SUGG_SAME_PARA_VILLAGE,
    SUGG_SAME_UPAZILA,
    SUGG_TOP_LIMIT,
)
from app.graph.algorithms import adamic_adar_index, bfs_ego
from app.graph.store import GraphStore, get_graph
from app.models.group import GroupMember
from app.models.institution import PersonInstitution
from app.models.note import Note, NoteMention
from app.models.person import Person
from app.schemas.suggestion import SuggestionEnvelope, SuggestionReason
from app.services.intel.dismissals import get_dismissed_keys
from app.services.media import get_storage_backend
from app.utils.bn_text import fold


def get_profile_suggestions(
    person_id: uuid.UUID,
    db: Session,
    store: GraphStore | None = None,
) -> list[SuggestionEnvelope]:
    """Calculate profile suggestions for a person (§11.1)."""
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

    # 1. Direct neighbors to exclude
    direct_neighbors = {e.target_id for e in store.get_neighbors(subject_id_str)}
    direct_neighbors.add(subject_id_str)

    # 2. Dismissed keys
    dismissed_keys = get_dismissed_keys("profile_person", db)

    # 3. Candidate pool generation (union, cap at 500)
    candidate_ids: set[str] = set()

    # 3a. Graph distance 2 neighbors
    ego_res = bfs_ego(store.adj, subject_id_str, depth=2, max_nodes=300)
    for nid in ego_res.node_ids:
        if nid not in direct_neighbors:
            candidate_ids.add(nid)

    # 3b. Same upazila candidates
    if subject.upazila_id:
        upz_persons = (
            db.query(Person.id)
            .filter(
                Person.upazila_id == subject.upazila_id,
                Person.id != subject.id,
                Person.deleted_at.is_(None),
            )
            .limit(100)
            .all()
        )
        for p in upz_persons:
            pid_str = str(p[0])
            if pid_str not in direct_neighbors:
                candidate_ids.add(pid_str)

    # 3c. Same institutions candidates
    subject_pis = (
        db.query(PersonInstitution)
        .filter(
            PersonInstitution.person_id == subject.id,
            PersonInstitution.deleted_at.is_(None),
        )
        .all()
    )
    inst_ids = [pi.institution_id for pi in subject_pis]
    if inst_ids:
        inst_persons = (
            db.query(PersonInstitution.person_id)
            .filter(
                PersonInstitution.institution_id.in_(inst_ids),
                PersonInstitution.person_id != subject.id,
                PersonInstitution.deleted_at.is_(None),
            )
            .limit(100)
            .all()
        )
        for p in inst_persons:
            pid_str = str(p[0])
            if pid_str not in direct_neighbors:
                candidate_ids.add(pid_str)

    # 3d. Same family group tree candidates
    subject_memberships = (
        db.query(GroupMember.root_group_id)
        .filter(
            GroupMember.person_id == subject.id,
            GroupMember.deleted_at.is_(None),
        )
        .all()
    )
    root_group_ids = [m[0] for m in subject_memberships]
    if root_group_ids:
        tree_persons = (
            db.query(GroupMember.person_id)
            .filter(
                GroupMember.root_group_id.in_(root_group_ids),
                GroupMember.person_id != subject.id,
                GroupMember.deleted_at.is_(None),
            )
            .limit(100)
            .all()
        )
        for p in tree_persons:
            pid_str = str(p[0])
            if pid_str not in direct_neighbors:
                candidate_ids.add(pid_str)

    # Cap candidate pool
    if len(candidate_ids) > SUGG_CANDIDATE_POOL_LIMIT:
        candidate_ids = set(list(candidate_ids)[:SUGG_CANDIDATE_POOL_LIMIT])

    if not candidate_ids:
        return []

    # 4. Fetch candidate person models
    cand_uuids = [uuid.UUID(cid) for cid in candidate_ids]
    candidates = (
        db.query(Person)
        .filter(Person.id.in_(cand_uuids), Person.deleted_at.is_(None))
        .all()
    )

    # Pre-fetch candidate institutions for fast lookup
    cand_pis = (
        db.query(PersonInstitution)
        .filter(
            PersonInstitution.person_id.in_(cand_uuids),
            PersonInstitution.deleted_at.is_(None),
        )
        .all()
    )
    pi_by_person: dict[uuid.UUID, list[PersonInstitution]] = {}
    for pi in cand_pis:
        pi_by_person.setdefault(pi.person_id, []).append(pi)

    # Pre-fetch candidate group roots
    cand_gms = (
        db.query(GroupMember)
        .filter(
            GroupMember.person_id.in_(cand_uuids),
            GroupMember.deleted_at.is_(None),
        )
        .all()
    )
    roots_by_person: dict[uuid.UUID, set[uuid.UUID]] = {}
    for gm in cand_gms:
        roots_by_person.setdefault(gm.person_id, set()).add(gm.root_group_id)

    # Pre-fetch co-mentions in notes
    # A note where subject is target and candidate is mentioned, or vice versa, or both mentioned
    co_mention_counts: dict[uuid.UUID, int] = {}
    notes_subject = (
        db.query(Note.id)
        .filter(Note.person_id == subject.id, Note.deleted_at.is_(None))
        .all()
    )
    subject_note_ids = {n[0] for n in notes_subject}

    if subject_note_ids:
        mentions_in_subject_notes = (
            db.query(NoteMention.person_id)
            .filter(
                NoteMention.note_id.in_(subject_note_ids),
                NoteMention.person_id.in_(cand_uuids),
            )
            .all()
        )
        for m in mentions_in_subject_notes:
            co_mention_counts[m[0]] = co_mention_counts.get(m[0], 0) + 1

    storage = get_storage_backend()
    subject_para_folded = fold(subject.para_village) if subject.para_village else ""

    scored_items: list[tuple[float, SuggestionEnvelope]] = []

    for cand in candidates:
        cand_id_str = str(cand.id)
        det_key = f"profile_person:{min(subject_id_str, cand_id_str)}:{max(subject_id_str, cand_id_str)}"
        if det_key in dismissed_keys:
            continue

        score = 0.0
        reasons: list[SuggestionReason] = []

        # Location feature (only highest applicable)
        cand_para_folded = fold(cand.para_village) if cand.para_village else ""
        if (
            subject_para_folded
            and cand_para_folded
            and subject_para_folded == cand_para_folded
        ):
            score += SUGG_SAME_PARA_VILLAGE
            reasons.append(
                SuggestionReason(
                    code="same_para_village",
                    label_bn="একই পাড়া/গ্রাম",
                    label_en="Same Para/Village",
                    weight=SUGG_SAME_PARA_VILLAGE,
                    evidence={"para_village": cand.para_village},
                )
            )
        elif (
            subject.upazila_id
            and cand.upazila_id
            and subject.upazila_id == cand.upazila_id
        ):
            score += SUGG_SAME_UPAZILA
            reasons.append(
                SuggestionReason(
                    code="same_upazila",
                    label_bn="একই উপজেলা",
                    label_en="Same Upazila",
                    weight=SUGG_SAME_UPAZILA,
                    evidence={"upazila_id": cand.upazila_id},
                )
            )
        elif (
            subject.district_id
            and cand.district_id
            and subject.district_id == cand.district_id
        ):
            score += SUGG_SAME_DISTRICT
            reasons.append(
                SuggestionReason(
                    code="same_district",
                    label_bn="একই জেলা",
                    label_en="Same District",
                    weight=SUGG_SAME_DISTRICT,
                    evidence={"district_id": cand.district_id},
                )
            )

        # Mutual Adamic-Adar (graph 2nd layer)
        aa_val = adamic_adar_index(store.adj, subject_id_str, cand_id_str)
        if aa_val > 0.0:
            aa_points = round(SUGG_MUTUAL_AA_FACTOR * min(aa_val, SUGG_MUTUAL_AA_MAX), 2)
            score += aa_points
            reasons.append(
                SuggestionReason(
                    code="mutual_aa",
                    label_bn="পারস্পরিক পরিচিত সংযোগ",
                    label_en="Mutual Connections",
                    weight=aa_points,
                    evidence={"adamic_adar_index": aa_val},
                )
            )

        # Institutions features
        cand_inst_list = pi_by_person.get(cand.id, [])
        matched_inst = False
        for s_pi in subject_pis:
            for c_pi in cand_inst_list:
                if s_pi.institution_id == c_pi.institution_id:
                    matched_inst = True
                    # Current overlap
                    if s_pi.is_current and c_pi.is_current:
                        score += SUGG_SAME_INSTITUTION_CURRENT
                        reasons.append(
                            SuggestionReason(
                                code="same_institution_current",
                                label_bn="একই প্রতিষ্ঠানে বর্তমানে কর্মরত",
                                label_en="Both Currently at Same Institution",
                                weight=SUGG_SAME_INSTITUTION_CURRENT,
                                evidence={"institution_id": str(s_pi.institution_id)},
                            )
                        )

                    # Tenure overlap >= 1 year
                    s_left = s_pi.left_year or 9999
                    c_left = c_pi.left_year or 9999
                    start_max = max(s_pi.joined_year or 0, c_pi.joined_year or 0)
                    end_min = min(s_left, c_left)
                    if (end_min - start_max) >= 1:
                        score += SUGG_INSTITUTION_OVERLAP_YEARS
                        reasons.append(
                            SuggestionReason(
                                code="institution_overlap_years",
                                label_bn="প্রতিষ্ঠানে যৌথ সময়কাল (১+ বছর)",
                                label_en="Overlapping Tenure (>=1 yr)",
                                weight=SUGG_INSTITUTION_OVERLAP_YEARS,
                                evidence={
                                    "institution_id": str(s_pi.institution_id),
                                    "overlap_years": end_min - start_max,
                                },
                            )
                        )

                    # Same designation at same institution
                    if (
                        s_pi.designation
                        and c_pi.designation
                        and fold(s_pi.designation) == fold(c_pi.designation)
                    ):
                        score += SUGG_SAME_DESIGNATION_SAME_INST
                        reasons.append(
                            SuggestionReason(
                                code="same_designation_same_inst",
                                label_bn="একই প্রতিষ্ঠানে একই পদবী",
                                label_en="Same Designation at Same Institution",
                                weight=SUGG_SAME_DESIGNATION_SAME_INST,
                                evidence={"designation": c_pi.designation},
                            )
                        )

        # Same designation anywhere (if not matched at same institution)
        if not matched_inst:
            s_desigs = {
                fold(pi.designation) for pi in subject_pis if pi.designation
            }
            c_desigs = {
                fold(pi.designation) for pi in cand_inst_list if pi.designation
            }
            if s_desigs.intersection(c_desigs):
                score += SUGG_SAME_DESIGNATION_ANY
                reasons.append(
                    SuggestionReason(
                        code="same_designation_any",
                        label_bn="একই পেশাগত পদবী",
                        label_en="Same Professional Designation",
                        weight=SUGG_SAME_DESIGNATION_ANY,
                    )
                )

        # Family group tree
        cand_roots = roots_by_person.get(cand.id, set())
        common_roots = set(root_group_ids).intersection(cand_roots)
        if common_roots:
            score += SUGG_SAME_FAMILY_TREE
            reasons.append(
                SuggestionReason(
                    code="same_family_group_tree",
                    label_bn="একই পারিবারিক বংশের অন্তর্ভুক্ত",
                    label_en="Belongs to Same Family Group Tree",
                    weight=SUGG_SAME_FAMILY_TREE,
                    evidence={"root_group_ids": [str(rid) for rid in common_roots]},
                )
            )

        # Co-mention in notes
        co_mentions = co_mention_counts.get(cand.id, 0)
        if co_mentions > 0:
            co_pts = min(co_mentions * SUGG_CO_MENTION_WEIGHT, SUGG_CO_MENTION_CAP)
            score += co_pts
            reasons.append(
                SuggestionReason(
                    code="co_mention",
                    label_bn="নোটে যৌথ উল্লেখ",
                    label_en="Co-mentioned in Notes",
                    weight=co_pts,
                    evidence={"co_mention_count": co_mentions},
                )
            )

        if score >= SUGG_MIN_THRESHOLD:
            conf = round(score / (score + 5.0), 2)
            c_thumb = (
                storage.get_url(cand.photo_thumb_key) if cand.photo_thumb_key else None
            )
            s_thumb = (
                storage.get_url(subject.photo_thumb_key)
                if subject.photo_thumb_key
                else None
            )

            envelope = SuggestionEnvelope(
                key=det_key,
                kind="profile_person",
                score=round(score, 2),
                confidence=conf,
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
                },
                reasons=reasons,
                dismissible=True,
            )
            scored_items.append((score, envelope))

    scored_items.sort(key=lambda x: x[0], reverse=True)
    return [item[1] for item in scored_items[:SUGG_TOP_LIMIT]]

"""Secret link prediction engine (§11.4).

Detects unrecorded or latent relationships between non-adjacent persons
using topological signals (Adamic-Adar), co-mentions, institutional time overlap,
age cohorts, shared household addresses, and indirect group links.
"""

from typing import Any
import uuid

from sqlalchemy.orm import Session

from app.core.constants import (
    SECRET_LINK_AA_FACTOR,
    SECRET_LINK_AA_MAX,
    SECRET_LINK_AGE_COHORT_DIFF,
    SECRET_LINK_AGE_COHORT_POINTS,
    SECRET_LINK_CO_MENTION_CAP,
    SECRET_LINK_CO_MENTION_WEIGHT,
    SECRET_LINK_GROUP_INDIRECT_POINTS,
    SECRET_LINK_HOUSEHOLD_MIN_CHARS,
    SECRET_LINK_HOUSEHOLD_POINTS,
    SECRET_LINK_INSTITUTION_MAX_POINTS,
    SECRET_LINK_INSTITUTION_MAX_YEARS,
    SECRET_LINK_THRESHOLD,
)
from app.graph.algorithms import adamic_adar_index, bfs_ego
from app.graph.store import GraphStore, get_graph
from app.models.group import GroupLink, GroupMember
from app.models.institution import PersonInstitution
from app.models.note import Note, NoteMention
from app.models.person import Person
from app.schemas.suggestion import SuggestionEnvelope, SuggestionReason
from app.services.intel.dismissals import get_dismissed_keys
from app.services.media import get_storage_backend
from app.utils.bn_text import fold


def predict_secret_links(
    person_id: uuid.UUID,
    db: Session,
    store: GraphStore | None = None,
) -> list[SuggestionEnvelope]:
    """Predict secret or latent connections for `person_id` (§11.4)."""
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

    # 1. Directly connected nodes in graph (to exclude)
    direct_neighbors = {e.target_id for e in store.get_neighbors(subject_id_str)}
    direct_neighbors.add(subject_id_str)

    # 2. Dismissed keys
    dismissed_keys = get_dismissed_keys("secret_link", db)

    # 3. Candidate pool: within 3 hops OR sharing institution OR sharing address
    candidate_ids: set[str] = set()

    # 3a. Within 3 hops
    ego_res = bfs_ego(store.adj, subject_id_str, depth=3, max_nodes=400)
    for nid in ego_res.node_ids:
        if nid not in direct_neighbors:
            candidate_ids.add(nid)

    # 3b. Sharing institution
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
        inst_pids = (
            db.query(PersonInstitution.person_id)
            .filter(
                PersonInstitution.institution_id.in_(inst_ids),
                PersonInstitution.person_id != subject.id,
                PersonInstitution.deleted_at.is_(None),
            )
            .limit(100)
            .all()
        )
        for p in inst_pids:
            pid_str = str(p[0])
            if pid_str not in direct_neighbors:
                candidate_ids.add(pid_str)

    # 3c. Sharing address (household)
    if subject.address_detail and len(subject.address_detail.strip()) >= SECRET_LINK_HOUSEHOLD_MIN_CHARS:
        addr_folded = fold(subject.address_detail)
        addr_pids = (
            db.query(Person.id)
            .filter(
                Person.id != subject.id,
                Person.address_detail.is_not(None),
                Person.deleted_at.is_(None),
            )
            .limit(50)
            .all()
        )
        for p in addr_pids:
            pid_str = str(p[0])
            if pid_str not in direct_neighbors:
                candidate_ids.add(pid_str)

    if not candidate_ids:
        return []

    cand_uuids = [uuid.UUID(cid) for cid in candidate_ids]
    candidates = (
        db.query(Person)
        .filter(Person.id.in_(cand_uuids), Person.deleted_at.is_(None))
        .all()
    )

    # Pre-fetch candidate institutions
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

    # Pre-fetch groups for subject and candidates
    all_subject_groups = (
        db.query(GroupMember.group_id)
        .filter(
            GroupMember.person_id == subject.id,
            GroupMember.deleted_at.is_(None),
        )
        .all()
    )
    subject_group_ids = {g[0] for g in all_subject_groups}

    cand_gms = (
        db.query(GroupMember.person_id, GroupMember.group_id)
        .filter(
            GroupMember.person_id.in_(cand_uuids),
            GroupMember.deleted_at.is_(None),
        )
        .all()
    )
    groups_by_cand: dict[uuid.UUID, set[uuid.UUID]] = {}
    for pid, gid in cand_gms:
        groups_by_cand.setdefault(pid, set()).add(gid)

    # Pre-fetch cross-group links between subject groups and candidate groups
    linked_group_pairs = set()
    if subject_group_ids:
        gl_rows = (
            db.query(GroupLink.from_group_id, GroupLink.to_group_id)
            .filter(
                GroupLink.deleted_at.is_(None),
                GroupLink.from_group_id.in_(subject_group_ids)
                | GroupLink.to_group_id.in_(subject_group_ids),
            )
            .all()
        )
        for f, t in gl_rows:
            linked_group_pairs.add((f, t))
            linked_group_pairs.add((t, f))

    # Pre-fetch co-mentions
    co_mention_counts: dict[uuid.UUID, int] = {}
    notes_subject = (
        db.query(Note.id)
        .filter(Note.person_id == subject.id, Note.deleted_at.is_(None))
        .all()
    )
    subject_note_ids = {n[0] for n in notes_subject}
    if subject_note_ids:
        mentions = (
            db.query(NoteMention.person_id)
            .filter(
                NoteMention.note_id.in_(subject_note_ids),
                NoteMention.person_id.in_(cand_uuids),
            )
            .all()
        )
        for m in mentions:
            co_mention_counts[m[0]] = co_mention_counts.get(m[0], 0) + 1

    storage = get_storage_backend()
    subject_addr_folded = (
        fold(subject.address_detail)
        if subject.address_detail
        and len(subject.address_detail.strip()) >= SECRET_LINK_HOUSEHOLD_MIN_CHARS
        else ""
    )

    scored_items: list[tuple[float, SuggestionEnvelope]] = []

    for cand in candidates:
        cand_id_str = str(cand.id)
        det_key = f"secret_link:{min(subject_id_str, cand_id_str)}:{max(subject_id_str, cand_id_str)}"
        if det_key in dismissed_keys:
            continue

        score = 0.0
        reasons: list[SuggestionReason] = []
        category_hint = "social"

        # 1. Adamic-Adar
        aa_val = adamic_adar_index(store.adj, subject_id_str, cand_id_str)
        if aa_val > 0.0:
            aa_pts = round(
                SECRET_LINK_AA_FACTOR * min(aa_val, SECRET_LINK_AA_MAX), 2
            )
            score += aa_pts
            reasons.append(
                SuggestionReason(
                    code="adamic_adar",
                    label_bn="নেটওয়ার্ক টপোলজিক্যাল নৈকট্য (Adamic-Adar)",
                    label_en="Network Topological Proximity (Adamic-Adar)",
                    weight=aa_pts,
                    evidence={"adamic_adar_index": aa_val},
                )
            )

        # 2. Co-mentions
        co_mentions = co_mention_counts.get(cand.id, 0)
        if co_mentions > 0:
            co_pts = min(
                co_mentions * SECRET_LINK_CO_MENTION_WEIGHT,
                SECRET_LINK_CO_MENTION_CAP,
            )
            score += co_pts
            reasons.append(
                SuggestionReason(
                    code="co_mention",
                    label_bn="নোট বা ডায়েরিতে যৌথ উল্লেখ",
                    label_en="Co-mentioned in Notes",
                    weight=co_pts,
                    evidence={"co_mention_count": co_mentions},
                )
            )

        # 3. Institution Time Overlap
        cand_inst_list = pi_by_person.get(cand.id, [])
        max_overlap_years = 0
        overlap_inst_name = None
        for s_pi in subject_pis:
            for c_pi in cand_inst_list:
                if s_pi.institution_id == c_pi.institution_id:
                    s_left = s_pi.left_year or 9999
                    c_left = c_pi.left_year or 9999
                    start_max = max(s_pi.joined_year or 0, c_pi.joined_year or 0)
                    end_min = min(s_left, c_left)
                    overlap = end_min - start_max
                    if overlap > max_overlap_years:
                        max_overlap_years = overlap
                        overlap_inst_name = s_pi.institution.name if s_pi.institution else "Institution"

        if max_overlap_years > 0:
            inst_pts = round(
                (min(max_overlap_years, SECRET_LINK_INSTITUTION_MAX_YEARS) / 10.0)
                * SECRET_LINK_INSTITUTION_MAX_POINTS,
                2,
            )
            score += inst_pts
            category_hint = "business"
            reasons.append(
                SuggestionReason(
                    code="institution_time_overlap",
                    label_bn=f"একই প্রতিষ্ঠানে {max_overlap_years} বছরের যৌথ কর্মকাল",
                    label_en=f"{max_overlap_years} years overlapping tenure at institution",
                    weight=inst_pts,
                    evidence={
                        "overlap_years": max_overlap_years,
                        "institution": overlap_inst_name,
                    },
                )
            )

        # 4. Age Cohort
        if subject.birth_year and cand.birth_year:
            diff = abs(subject.birth_year - cand.birth_year)
            if diff <= SECRET_LINK_AGE_COHORT_DIFF:
                same_para = (
                    subject.para_village
                    and cand.para_village
                    and fold(subject.para_village) == fold(cand.para_village)
                )
                same_inst = bool(cand_inst_list and subject_pis)
                if same_para or same_inst:
                    score += SECRET_LINK_AGE_COHORT_POINTS
                    reasons.append(
                        SuggestionReason(
                            code="age_cohort",
                            label_bn="একই বয়সের সমসাময়িক (সহপাঠী/সমবয়সী সম্ভাব্য)",
                            label_en="Age Cohort (within 3 years) & Shared Environment",
                            weight=SECRET_LINK_AGE_COHORT_POINTS,
                            evidence={"birth_year_diff": diff},
                        )
                    )

        # 5. Same Household Address Signal
        if subject_addr_folded and cand.address_detail:
            cand_addr_folded = fold(cand.address_detail)
            if (
                len(cand_addr_folded) >= SECRET_LINK_HOUSEHOLD_MIN_CHARS
                and subject_addr_folded == cand_addr_folded
            ):
                score += SECRET_LINK_HOUSEHOLD_POINTS
                category_hint = "family"
                reasons.append(
                    SuggestionReason(
                        code="same_household_signal",
                        label_bn="একই ঠিকানা/বাসভবন (পারিবারিক বা গৃহস্থালি সম্পর্ক সম্ভাব্য)",
                        label_en="Identical Residential Address (Probable Household/Family)",
                        weight=SECRET_LINK_HOUSEHOLD_POINTS,
                        evidence={"address": cand.address_detail},
                    )
                )

        # 6. Group to Group Indirect Link
        cand_groups = groups_by_cand.get(cand.id, set())
        has_indirect_group = any(
            (s_gid, c_gid) in linked_group_pairs
            for s_gid in subject_group_ids
            for c_gid in cand_groups
        )
        if has_indirect_group:
            score += SECRET_LINK_GROUP_INDIRECT_POINTS
            reasons.append(
                SuggestionReason(
                    code="group_to_group_indirect",
                    label_bn="সংযুক্ত দুটি বংশ/গ্রুপের সদস্য",
                    label_en="Belongs to linked kinship groups",
                    weight=SECRET_LINK_GROUP_INDIRECT_POINTS,
                )
            )

        if score >= SECRET_LINK_THRESHOLD:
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
                kind="secret_link",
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
                    "category_hint": category_hint,
                },
                reasons=reasons,
                dismissible=True,
            )
            scored_items.append((score, envelope))

    scored_items.sort(key=lambda x: x[0], reverse=True)
    return [item[1] for item in scored_items]

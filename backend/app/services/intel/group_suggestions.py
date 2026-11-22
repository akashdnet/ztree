"""Family-group member and person-to-group suggestions engine (§11.2).

Suggests:
1. Candidate members for a family sub-group based on kinship edges to existing members.
2. Candidate groups for a person based on connections to existing group members.
"""

import uuid
from typing import Any

from sqlalchemy.orm import Session

from app.core.constants import (
    GROUP_SUGG_ANCHOR_MULTIPLIER,
    GROUP_SUGG_EXTRA_MEMBER_POINTS,
    GROUP_SUGG_POINTS,
    GROUP_SUGG_TOP_LIMIT,
    PERSON_GROUPS_TOP_LIMIT,
)
from app.graph.store import GraphStore, get_graph
from app.models.group import FamilyGroup, GroupMember
from app.models.person import Person
from app.models.relationship import Relationship
from app.schemas.suggestion import SuggestionEnvelope, SuggestionReason
from app.services.groups import get_group_descendant_ids
from app.services.intel.dismissals import get_dismissed_keys
from app.services.media import get_storage_backend


def get_group_member_suggestions(
    group_id: uuid.UUID,
    db: Session,
    store: GraphStore | None = None,
) -> list[SuggestionEnvelope]:
    """Suggest members to add to a group or sub-group (§11.2)."""
    if store is None:
        store = get_graph(db)

    group = (
        db.query(FamilyGroup)
        .filter(FamilyGroup.id == group_id, FamilyGroup.deleted_at.is_(None))
        .first()
    )
    if not group:
        return []

    # 1. Existing members in the entire root tree
    tree_member_rows = (
        db.query(GroupMember.person_id)
        .filter(
            GroupMember.root_group_id == group.root_group_id,
            GroupMember.deleted_at.is_(None),
        )
        .all()
    )
    tree_member_ids = {str(r[0]) for r in tree_member_rows}
    tree_member_uuids = {r[0] for r in tree_member_rows}

    if not tree_member_ids:
        return []

    # 2. Dismissed keys
    dismissed_keys = get_dismissed_keys("group_member", db)

    # 3. For each tree member, inspect family edges
    # candidate_id -> {"points": float, "linking_members": list[dict]}
    candidate_scores: dict[str, dict[str, Any]] = {}
    anchor_id_str = str(group.anchor_person_id) if group.anchor_person_id else None

    # Load active family relationships involving tree members
    for m_id_str in tree_member_ids:
        edges = store.get_neighbors(m_id_str)
        is_anchor = (m_id_str == anchor_id_str)

        for edge in edges:
            if edge.category != "family" or edge.status == "ended":
                continue

            target_id = edge.target_id
            if target_id in tree_member_ids:
                continue

            det_key = f"group_member:{group.id}:{target_id}"
            if det_key in dismissed_keys:
                continue

            # Base points from relationship type
            code = edge.type_code
            base_pts = GROUP_SUGG_POINTS.get(code, 1)

            # Double if touches anchor
            multiplier = GROUP_SUGG_ANCHOR_MULTIPLIER if is_anchor else 1.0
            pts = base_pts * multiplier

            if target_id not in candidate_scores:
                candidate_scores[target_id] = {
                    "total_points": 0.0,
                    "linking_members": [],
                }

            candidate_scores[target_id]["total_points"] += pts
            candidate_scores[target_id]["linking_members"].append(
                {
                    "member_id": m_id_str,
                    "type_code": code,
                    "points": pts,
                    "is_anchor": is_anchor,
                }
            )

    if not candidate_scores:
        return []

    # Fetch candidate person details
    cand_uuids = [uuid.UUID(cid) for cid in candidate_scores.keys()]
    cand_persons = (
        db.query(Person)
        .filter(Person.id.in_(cand_uuids), Person.deleted_at.is_(None))
        .all()
    )
    person_map = {str(p.id): p for p in cand_persons}

    storage = get_storage_backend()
    results: list[tuple[float, SuggestionEnvelope]] = []

    for cid, data in candidate_scores.items():
        person = person_map.get(cid)
        if not person:
            continue

        linking = data["linking_members"]
        # Extra points for multiple distinct members linked
        distinct_members_count = len({m["member_id"] for m in linking})
        extra_pts = (
            (distinct_members_count - 1) * GROUP_SUGG_EXTRA_MEMBER_POINTS
            if distinct_members_count > 1
            else 0.0
        )

        final_score = data["total_points"] + extra_pts
        conf = round(final_score / (final_score + 5.0), 2)

        reasons: list[SuggestionReason] = []
        for link in linking:
            m_node = store.get_node(link["member_id"])
            m_name = m_node.full_name if m_node else "Tree Member"
            anchor_text = " (অ্যাঙ্কর ব্যক্তি)" if link["is_anchor"] else ""
            reasons.append(
                SuggestionReason(
                    code="family_connection",
                    label_bn=f"{m_name}-এর সাথে {link['type_code']} সম্পর্ক{anchor_text}",
                    label_en=f"{link['type_code']} relation to {m_name}",
                    weight=link["points"],
                    evidence=link,
                )
            )

        if extra_pts > 0:
            reasons.append(
                SuggestionReason(
                    code="multiple_tree_members",
                    label_bn=f"বংশের {distinct_members_count} জন সদস্যের সাথে সম্পর্ক",
                    label_en=f"Linked to {distinct_members_count} members in family tree",
                    weight=extra_pts,
                    evidence={"distinct_members": distinct_members_count},
                )
            )

        p_thumb = (
            storage.get_url(person.photo_thumb_key)
            if person.photo_thumb_key
            else None
        )

        envelope = SuggestionEnvelope(
            key=f"group_member:{group.id}:{person.id}",
            kind="group_member",
            score=round(final_score, 2),
            confidence=conf,
            subject={
                "id": str(group.id),
                "name": group.name,
                "kind": group.kind,
            },
            candidate={
                "id": str(person.id),
                "full_name": person.full_name,
                "occupation": person.occupation,
                "photo_thumb_url": p_thumb,
            },
            reasons=reasons,
            dismissible=True,
        )
        results.append((final_score, envelope))

    results.sort(key=lambda x: x[0], reverse=True)
    return [r[1] for r in results[:GROUP_SUGG_TOP_LIMIT]]


def get_person_group_suggestions(
    person_id: uuid.UUID,
    db: Session,
    store: GraphStore | None = None,
) -> list[SuggestionEnvelope]:
    """Suggest groups for a person to join based on member connections (§11.2)."""
    if store is None:
        store = get_graph(db)

    person = (
        db.query(Person)
        .filter(Person.id == person_id, Person.deleted_at.is_(None))
        .first()
    )
    if not person:
        return []

    person_id_str = str(person_id)

    # 1. Groups person already belongs to
    existing_memberships = (
        db.query(GroupMember.group_id)
        .filter(
            GroupMember.person_id == person_id,
            GroupMember.deleted_at.is_(None),
        )
        .all()
    )
    existing_group_ids = {m[0] for m in existing_memberships}

    # 2. Dismissed keys
    dismissed_keys = get_dismissed_keys("person_group", db)

    # 3. Find connected persons in graph
    neighbors = store.get_neighbors(person_id_str)
    neighbor_map = {e.target_id: e for e in neighbors if e.status != "ended"}

    if not neighbor_map:
        return []

    neighbor_uuids = [uuid.UUID(nid) for nid in neighbor_map.keys()]

    # 4. Find active groups containing these neighbors
    group_memberships = (
        db.query(GroupMember, FamilyGroup)
        .join(FamilyGroup, GroupMember.group_id == FamilyGroup.id)
        .filter(
            GroupMember.person_id.in_(neighbor_uuids),
            GroupMember.deleted_at.is_(None),
            FamilyGroup.deleted_at.is_(None),
            FamilyGroup.id.not_in(existing_group_ids) if existing_group_ids else True,
        )
        .all()
    )

    # Aggregate scores per group
    # group_id -> {"group": FamilyGroup, "score": float, "links": list}
    group_scores: dict[uuid.UUID, dict[str, Any]] = {}

    for gm, grp in group_memberships:
        edge = neighbor_map.get(str(gm.person_id))
        if not edge:
            continue

        det_key = f"person_group:{person.id}:{grp.id}"
        if det_key in dismissed_keys:
            continue

        # Points logic:
        # family groups: family edges points
        # political/friend groups: strength
        if grp.kind == "family":
            if edge.category != "family":
                continue
            pts = float(GROUP_SUGG_POINTS.get(edge.type_code, 1))
        else:
            if edge.category not in ("social", "power", "business"):
                continue
            pts = float(edge.strength)

        if grp.id not in group_scores:
            group_scores[grp.id] = {
                "group": grp,
                "score": 0.0,
                "links": [],
            }

        group_scores[grp.id]["score"] += pts
        group_scores[grp.id]["links"].append(
            {
                "member_id": str(gm.person_id),
                "role_label": gm.role_label,
                "category": edge.category,
                "type_code": edge.type_code,
                "points": pts,
            }
        )

    if not group_scores:
        return []

    storage = get_storage_backend()
    p_thumb = (
        storage.get_url(person.photo_thumb_key)
        if person.photo_thumb_key
        else None
    )

    results: list[tuple[float, SuggestionEnvelope]] = []

    for grp_id, data in group_scores.items():
        grp = data["group"]
        score = data["score"]
        conf = round(score / (score + 5.0), 2)

        reasons: list[SuggestionReason] = []
        for l in data["links"]:
            m_node = store.get_node(l["member_id"])
            m_name = m_node.full_name if m_node else "Group Member"
            reasons.append(
                SuggestionReason(
                    code="member_connection",
                    label_bn=f"গ্রুপের সদস্য {m_name}-এর সাথে সম্পর্ক",
                    label_en=f"Connected to member {m_name}",
                    weight=l["points"],
                    evidence=l,
                )
            )

        envelope = SuggestionEnvelope(
            key=f"person_group:{person.id}:{grp.id}",
            kind="person_group",
            score=round(score, 2),
            confidence=conf,
            subject={
                "id": str(person.id),
                "full_name": person.full_name,
                "photo_thumb_url": p_thumb,
            },
            candidate={
                "id": str(grp.id),
                "name": grp.name,
                "kind": grp.kind,
            },
            reasons=reasons,
            dismissible=True,
        )
        results.append((score, envelope))

    results.sort(key=lambda x: x[0], reverse=True)
    return [r[1] for r in results[:PERSON_GROUPS_TOP_LIMIT]]

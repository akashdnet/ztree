"""Community clustering suggestions and stress clusters service (§12.2.3, §12.3.7)."""

from collections import defaultdict, deque
from datetime import UTC, datetime, timedelta
import uuid
from typing import Any

from sqlalchemy import select, and_, or_
from sqlalchemy.orm import Session

from app.core.constants import (
    COMMUNITY_COVERAGE_THRESHOLD,
    MIN_COMMUNITY_CLUSTER_SIZE,
)
from app.graph.algorithms import detect_communities
from app.graph.store import GraphStore, StoredEdge
from app.models.group import GroupMember
from app.models.note import Note, NoteMention
from app.schemas.intel import (
    AlertPersonInfo,
    AutoClusterAlert,
    StressClusterEdge,
    StressClusterItem,
    StressClusterResponse,
)
from app.services.intel.helpers import build_person_info


def compute_auto_clusters(
    store: GraphStore,
    db: Session,
) -> list[AutoClusterAlert]:
    """Compute community clustering suggestions (§12.2.3).

    From detect_communities(): clusters with >= 3 members where NO single
    family_group / friend_gang contains >= 70% of them -> suggest creating a group.
    """
    adj = store._adj
    comm_map = detect_communities(adj)
    if not comm_map:
        return []

    # Invert community mapping
    comm_members: dict[int, list[str]] = defaultdict(list)
    for node_id, comm_id in comm_map.items():
        comm_members[comm_id].append(node_id)

    suggestions: list[AutoClusterAlert] = []

    for comm_id, members in comm_members.items():
        if len(members) < MIN_COMMUNITY_CLUSTER_SIZE:
            continue

        member_uuids = []
        for mid in members:
            try:
                member_uuids.append(uuid.UUID(mid))
            except ValueError:
                continue

        if not member_uuids:
            continue

        # Check existing groups containing these members
        stmt = (
            select(GroupMember.group_id, GroupMember.person_id)
            .where(
                and_(
                    GroupMember.person_id.in_(member_uuids),
                    GroupMember.deleted_at.is_(None),
                )
            )
        )
        rows = db.execute(stmt).all()

        # Count how many members belong to each group
        group_member_counts: dict[uuid.UUID, int] = defaultdict(int)
        for gid, pid in rows:
            group_member_counts[gid] += 1

        max_in_group = max(group_member_counts.values()) if group_member_counts else 0
        coverage_ratio = round(max_in_group / len(members), 4)

        if coverage_ratio >= COMMUNITY_COVERAGE_THRESHOLD:
            continue  # Already well-covered by an existing group

        # Determine dominant edge category within this cluster
        member_set = set(members)
        cat_counts: dict[str, int] = defaultdict(int)
        for u in members:
            for e in adj.get(u, []):
                if e.target_id in member_set and e.status != "ended" and e.category != "conflict":
                    cat_counts[e.category] += 1

        dominant_cat = max(cat_counts, key=cat_counts.get) if cat_counts else "social"
        if dominant_cat == "power":
            suggested_kind = "political_circle"
            suggested_name = f"রাজনৈতিক বলয় (ক্লাস্টার {comm_id + 1})"
        elif dominant_cat == "business":
            suggested_kind = "other"
            suggested_name = f"ব্যবসায়িক চক্র (ক্লাস্টার {comm_id + 1})"
        elif dominant_cat == "family":
            suggested_kind = "family"
            suggested_name = f"পারিবারিক শাখা (ক্লাস্টার {comm_id + 1})"
        else:
            suggested_kind = "friend_gang"
            suggested_name = f"বন্ধু চক্র (ক্লাস্টার {comm_id + 1})"

        sorted_m = sorted(members)
        suggestions.append(
            AutoClusterAlert(
                key=f"auto_cluster:{comm_id}:{sorted_m[0]}",
                community_id=comm_id,
                size=len(members),
                members=[build_person_info(m, store) for m in members],
                suggested_name=suggested_name,
                suggested_kind=suggested_kind,
                coverage_ratio=coverage_ratio,
            )
        )

    suggestions.sort(key=lambda s: -s.size)
    return suggestions


def compute_stress_clusters(
    store: GraphStore,
    db: Session,
) -> StressClusterResponse:
    """Compute stress clusters (§12.3.7).

    Connected components over edges that are `strained` or `conflict`, size >= 3;
    severity = #urgent unresolved notes + #negative notes (60 d) inside the component.
    """
    adj = store._adj

    # Build undirected adjacency of strained/conflict edges
    stress_adj: dict[str, list[StoredEdge]] = defaultdict(list)
    for u, edges in adj.items():
        for e in edges:
            if (e.status == "strained" or e.category == "conflict") and e.status != "ended":
                stress_adj[u].append(e)

    visited: set[str] = set()
    components: list[set[str]] = []

    for node in stress_adj.keys():
        if node in visited:
            continue

        comp = set()
        queue = deque([node])
        visited.add(node)

        while queue:
            curr = queue.popleft()
            comp.add(curr)
            for e in stress_adj.get(curr, []):
                nxt = e.target_id
                if nxt not in visited:
                    visited.add(nxt)
                    queue.append(nxt)

        if len(comp) >= 3:
            components.append(comp)

    if not components:
        return StressClusterResponse(clusters=[], total_clusters=0)

    now = datetime.now(UTC)
    sixty_days_ago = now - timedelta(days=60)

    cluster_items: list[StressClusterItem] = []

    for comp in components:
        comp_uuids = []
        for mid in comp:
            try:
                comp_uuids.append(uuid.UUID(mid))
            except ValueError:
                continue

        # Collect edges within component (deduplicated)
        seen_edges = set()
        cluster_edges: list[StressClusterEdge] = []
        for u in comp:
            for e in stress_adj.get(u, []):
                v = e.target_id
                if v in comp:
                    pair = (min(u, v), max(u, v))
                    if pair not in seen_edges:
                        seen_edges.add(pair)
                        cluster_edges.append(
                            StressClusterEdge(
                                source=pair[0],
                                target=pair[1],
                                category=e.category,
                                status=e.status,
                                strength=e.strength,
                            )
                        )

        # Query direct and mentioned notes for all persons in component
        # 1. Notes where person_id in comp
        direct_notes = db.query(Note).filter(
            and_(
                Note.person_id.in_(comp_uuids),
                Note.deleted_at.is_(None),
            )
        ).all()

        # 2. Notes mentioning persons in comp
        mention_note_ids = (
            db.query(NoteMention.note_id)
            .filter(NoteMention.person_id.in_(comp_uuids))
            .subquery()
        )
        mention_notes = db.query(Note).filter(
            and_(
                Note.id.in_(select(mention_note_ids)),
                Note.deleted_at.is_(None),
            )
        ).all()

        # Deduplicate all notes touching component
        all_notes_dict: dict[uuid.UUID, Note] = {}
        for n in direct_notes:
            all_notes_dict[n.id] = n
        for n in mention_notes:
            all_notes_dict[n.id] = n

        all_notes = list(all_notes_dict.values())

        urgent_unresolved = sum(
            1 for n in all_notes if n.priority == "urgent" and not n.is_resolved
        )
        negative_notes_60d = sum(
            1
            for n in all_notes
            if n.sentiment == -1
            and (n.created_at >= sixty_days_ago if n.created_at else False)
        )

        severity = urgent_unresolved + negative_notes_60d
        sorted_m = sorted(comp)

        cluster_items.append(
            StressClusterItem(
                key=f"stress_cluster:{sorted_m[0]}",
                size=len(comp),
                severity=severity,
                urgent_unresolved_count=urgent_unresolved,
                negative_notes_count=negative_notes_60d,
                members=[build_person_info(m, store) for m in sorted_m],
                edges=cluster_edges,
            )
        )

    cluster_items.sort(key=lambda c: (-c.severity, -c.size))
    return StressClusterResponse(
        clusters=cluster_items,
        total_clusters=len(cluster_items),
    )

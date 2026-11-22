"""Signed-graph alerts service (§12.2.1, §12.2.2).

Detects:
1. Double agents / dual loyalties (Unstable triangles)
2. Opponent-circle infiltration risks
"""

import uuid
from typing import Any

from sqlalchemy.orm import Session

from app.core.constants import (
    ALERT_MIN_STRENGTH,
    DOUBLE_AGENT_MIN_STRENGTH,
    OPPONENT_CIRCLE_CLOSENESS,
    OWNER_INNER_CIRCLE_CLOSENESS,
)
from app.graph.algorithms import closeness_from
from app.graph.store import GraphStore, StoredEdge, StoredNode
from app.models.person import Person
from app.schemas.intel import (
    AlertPersonInfo,
    AlertsResponse,
    DoubleAgentAlert,
    OpponentCircleRiskAlert,
    OpponentNeighbor,
)


def _build_person_info(
    person_id: str,
    store: GraphStore,
    db_persons: dict[str, Person] | None = None,
) -> AlertPersonInfo:
    """Build standardized person summary for alert representations."""
    st_node = store._nodes.get(person_id)
    if st_node:
        return AlertPersonInfo(
            id=person_id,
            full_name=st_node.full_name,
            occupation=st_node.occupation,
            photo_thumb_url=None,
            is_ego=st_node.is_ego,
        )

    db_p = db_persons.get(person_id) if db_persons else None
    if db_p:
        return AlertPersonInfo(
            id=str(db_p.id),
            full_name=db_p.full_name,
            occupation=db_p.occupation,
            photo_thumb_url=None,
            is_ego=db_p.is_self,
        )

    return AlertPersonInfo(
        id=person_id,
        full_name="Unknown Person",
        occupation=None,
        photo_thumb_url=None,
        is_ego=False,
    )


def compute_alerts(
    store: GraphStore,
    db: Session,
) -> AlertsResponse:
    """Compute signed-graph alerts (§12.2)."""
    adj = store._adj
    nodes = store._nodes

    owner_id = store.get_ego_id()
    closeness_map: dict[str, float] = {}
    if owner_id:
        closeness_map = closeness_from(adj, owner_id, max_hops=4)

    # 1. Double Agent / Dual Loyalty Triangles (§12.2.1)
    double_agents: list[DoubleAgentAlert] = []
    seen_triangles: set[str] = set()

    # Pre-index conflict edges for O(1) lookup: (min_id, max_id) -> StoredEdge
    conflict_edges_map: dict[tuple[str, str], StoredEdge] = {}
    for u, edges in adj.items():
        for e in edges:
            if e.category == "conflict" and e.status in ("active", "strained") and e.strength >= ALERT_MIN_STRENGTH:
                v = e.target_id
                pair_key = (min(u, v), max(u, v))
                if pair_key not in conflict_edges_map or e.strength > conflict_edges_map[pair_key].strength:
                    conflict_edges_map[pair_key] = e

    # Find X with positive edges (strength >= DOUBLE_AGENT_MIN_STRENGTH) to both A and B, where A-B is conflict
    for x_id, edges in adj.items():
        # Candidate positive neighbors of X
        pos_neighbors: dict[str, StoredEdge] = {}
        for e in edges:
            if e.category != "conflict" and e.status in ("active", "strained") and e.strength >= DOUBLE_AGENT_MIN_STRENGTH:
                pos_neighbors[e.target_id] = e

        pos_list = list(pos_neighbors.keys())
        n_pos = len(pos_list)
        if n_pos < 2:
            continue

        for i in range(n_pos):
            a_id = pos_list[i]
            edge_xa = pos_neighbors[a_id]
            for j in range(i + 1, n_pos):
                b_id = pos_list[j]
                edge_xb = pos_neighbors[b_id]

                # Check if conflict edge exists between A and B
                ab_key = (min(a_id, b_id), max(a_id, b_id))
                conf_edge = conflict_edges_map.get(ab_key)
                if not conf_edge:
                    continue

                triangle_key = f"double_agent:{x_id}:{ab_key[0]}:{ab_key[1]}"
                if triangle_key in seen_triangles:
                    continue
                seen_triangles.add(triangle_key)

                # Severity calculation
                is_owner_involved = False
                a_closeness = closeness_map.get(a_id, 0.0)
                b_closeness = closeness_map.get(b_id, 0.0)

                if (owner_id and (a_id == owner_id or b_id == owner_id)) or (
                    a_closeness >= OWNER_INNER_CIRCLE_CLOSENESS
                    or b_closeness >= OWNER_INNER_CIRCLE_CLOSENESS
                ):
                    severity = "high"
                    is_owner_involved = True
                else:
                    severity = "medium"

                sev_score = round(min(edge_xa.weight, edge_xb.weight), 4)

                double_agents.append(
                    DoubleAgentAlert(
                        key=triangle_key,
                        person_x=_build_person_info(x_id, store),
                        person_a=_build_person_info(ab_key[0], store),
                        person_b=_build_person_info(ab_key[1], store),
                        strength_a=edge_xa.strength,
                        strength_b=edge_xb.strength,
                        conflict_strength=conf_edge.strength,
                        severity=severity,
                        severity_score=sev_score,
                        is_owner_involved=is_owner_involved,
                    )
                )

    # Sort double agents by severity (high first) then severity_score descending
    double_agents.sort(
        key=lambda d: (0 if d.severity == "high" else 1, -d.severity_score)
    )

    # 2. Opponent-Circle Risk (§12.2.2)
    opponent_risks: list[OpponentCircleRiskAlert] = []
    if owner_id:
        # Direct opponents to owner
        owner_edges = adj.get(owner_id, [])
        for e_owner in owner_edges:
            if (
                e_owner.category == "conflict"
                and e_owner.status in ("active", "strained")
                and e_owner.strength >= ALERT_MIN_STRENGTH
            ):
                opp_id = e_owner.target_id
                opp_edges = adj.get(opp_id, [])

                infiltrated: list[OpponentNeighbor] = []
                total_risk = 0.0

                for e_opp in opp_edges:
                    p_id = e_opp.target_id
                    if p_id == owner_id:
                        continue

                    # Positive neighbor to opponent with strength >= 3
                    if (
                        e_opp.category != "conflict"
                        and e_opp.status in ("active", "strained")
                        and e_opp.strength >= DOUBLE_AGENT_MIN_STRENGTH
                    ):
                        p_closeness = closeness_map.get(p_id, 0.0)
                        if p_closeness >= OPPONENT_CIRCLE_CLOSENESS:
                            contrib = round(p_closeness * e_opp.weight, 4)
                            total_risk += contrib
                            infiltrated.append(
                                OpponentNeighbor(
                                    person=_build_person_info(p_id, store),
                                    closeness=p_closeness,
                                    strength=e_opp.strength,
                                    contribution=contrib,
                                )
                            )

                if infiltrated:
                    infiltrated.sort(key=lambda x: -x.contribution)
                    opponent_risks.append(
                        OpponentCircleRiskAlert(
                            key=f"opponent_risk:{opp_id}",
                            opponent=_build_person_info(opp_id, store),
                            conflict_strength=e_owner.strength,
                            total_risk=round(total_risk, 4),
                            infiltrated_neighbors=infiltrated,
                        )
                    )

        opponent_risks.sort(key=lambda r: -r.total_risk)

    return AlertsResponse(
        double_agents=double_agents,
        opponent_risks=opponent_risks,
        total_alerts=len(double_agents) + len(opponent_risks),
    )

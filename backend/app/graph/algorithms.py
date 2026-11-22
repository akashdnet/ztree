"""Pure graph algorithms for Personal Graph Engine (§10.2).

All algorithms operate on plain Python data structures (adjacency dicts)
without any database dependencies, ensuring clean separation and testability.
"""

from collections import deque
import heapq
import math
from typing import Any, Iterable, NamedTuple


class PathResult(NamedTuple):
    node_ids: list[str]
    total_cost: float
    edges: list[dict[str, Any]]
    found: bool


class EgoResult(NamedTuple):
    node_ids: set[str]
    edges: list[dict[str, Any]]
    truncated: bool


def bfs_ego(
    adj: dict[str, list[Any]],
    center_id: str,
    depth: int = 1,
    categories: set[str] | list[str] | None = None,
    min_strength: int = 1,
    include_ended: bool = False,
    max_nodes: int = 300,
) -> EgoResult:
    """Ego neighborhood retrieval with breadth-first search (§10.2).

    Expands from `center_id` up to `depth` hops.
    Applies edge filters (category, min_strength, status).
    Caps response nodes at `max_nodes`, prioritizing lower depth and higher strength.
    """
    if center_id not in adj and not any(center_id in [e.target_id for el in adj.values() for e in el]):
        return EgoResult(node_ids=set(), edges=[], truncated=False)

    cat_set = set(categories) if categories else None

    # Queue holds: (node_id, current_depth)
    queue: deque[tuple[str, int]] = deque([(center_id, 0)])
    visited_depth: dict[str, int] = {center_id: 0}
    # To prioritize nodes if count exceeds max_nodes
    node_max_strength: dict[str, int] = {center_id: 5}

    all_candidate_edges: list[dict[str, Any]] = []
    seen_edge_keys: set[tuple[str, str, str]] = set()

    while queue:
        curr, d = queue.popleft()
        if d >= depth:
            continue

        neighbors = adj.get(curr, [])
        for edge in neighbors:
            # 1. Filter ended
            if not include_ended and edge.status == "ended":
                continue
            # 2. Filter min strength
            if edge.strength < min_strength:
                continue
            # 3. Filter category
            if cat_set and edge.category not in cat_set:
                continue

            target = edge.target_id

            # Update highest connection strength to this target
            if target not in node_max_strength or edge.strength > node_max_strength[target]:
                node_max_strength[target] = edge.strength

            if target not in visited_depth:
                visited_depth[target] = d + 1
                queue.append((target, d + 1))

    # Determine if truncation is necessary
    truncated = False
    if len(visited_depth) > max_nodes:
        truncated = True
        # Sort nodes: center first, then lower depth, then higher strength
        def sort_key(nid: str) -> tuple[int, int, int]:
            if nid == center_id:
                return (0, 0, 0)
            return (1, visited_depth.get(nid, 99), -node_max_strength.get(nid, 0))

        sorted_nodes = sorted(visited_depth.keys(), key=sort_key)
        selected_nodes = set(sorted_nodes[:max_nodes])
    else:
        selected_nodes = set(visited_depth.keys())

    # Collect edges only between selected nodes
    for u in selected_nodes:
        for edge in adj.get(u, []):
            v = edge.target_id
            if v not in selected_nodes:
                continue
            if not include_ended and edge.status == "ended":
                continue
            if edge.strength < min_strength:
                continue
            if cat_set and edge.category not in cat_set:
                continue

            # Canonical edge deduplication for response (undirected pair with rel_id)
            edge_key = (
                min(u, v),
                max(u, v),
                getattr(edge, "rel_id", f"{edge.category}:{edge.type_code}"),
            )
            if edge_key not in seen_edge_keys:
                seen_edge_keys.add(edge_key)
                all_candidate_edges.append(
                    {
                        "source": u,
                        "target": v,
                        "weight": edge.weight,
                        "category": edge.category,
                        "status": edge.status,
                        "strength": edge.strength,
                        "type_code": edge.type_code,
                        "label": edge.custom_label,
                        "rel_id": getattr(edge, "rel_id", None),
                    }
                )

    return EgoResult(node_ids=selected_nodes, edges=all_candidate_edges, truncated=truncated)


def dijkstra_shortest(
    adj: dict[str, list[Any]],
    source_id: str,
    target_id: str,
    include_conflict: bool = False,
    max_hops: int = 6,
) -> PathResult:
    """Shortest path between two nodes using Dijkstra's algorithm (§10.2).

    Edge cost is 1.0 / weight.
    Conflict edges are excluded unless include_conflict=True.
    Ended edges are excluded.
    Maximum hops capped at max_hops (default 6).
    """
    if source_id == target_id:
        return PathResult(node_ids=[source_id], total_cost=0.0, edges=[], found=True)

    if source_id not in adj or target_id not in adj:
        return PathResult(node_ids=[], total_cost=0.0, edges=[], found=False)

    # Priority queue stores: (accumulated_cost, hops, current_node, path_nodes, path_edges)
    pq: list[tuple[float, int, str, list[str], list[dict[str, Any]]]] = [
        (0.0, 0, source_id, [source_id], [])
    ]
    # Keep track of best cost to node at specific or lower hop count
    visited_cost: dict[str, float] = {source_id: 0.0}

    while pq:
        cost, hops, curr, path, edges = heapq.heappop(pq)

        if curr == target_id:
            return PathResult(
                node_ids=path,
                total_cost=round(cost, 4),
                edges=edges,
                found=True,
            )

        if hops >= max_hops:
            continue

        if cost > visited_cost.get(curr, float("inf")):
            continue

        for edge in adj.get(curr, []):
            # Exclude ended
            if edge.status == "ended":
                continue
            # Exclude conflict unless requested
            if not include_conflict and edge.category == "conflict":
                continue
            # Weight must be positive
            if edge.weight <= 0:
                continue

            edge_cost = 1.0 / edge.weight
            next_cost = cost + edge_cost
            next_node = edge.target_id

            if next_cost < visited_cost.get(next_node, float("inf")):
                visited_cost[next_node] = next_cost
                next_edge_dict = {
                    "source": curr,
                    "target": next_node,
                    "weight": edge.weight,
                    "category": edge.category,
                    "status": edge.status,
                    "strength": edge.strength,
                    "type_code": edge.type_code,
                    "label": edge.custom_label,
                    "rel_id": getattr(edge, "rel_id", None),
                }
                heapq.heappush(
                    pq,
                    (
                        next_cost,
                        hops + 1,
                        next_node,
                        path + [next_node],
                        edges + [next_edge_dict],
                    ),
                )

    return PathResult(node_ids=[], total_cost=0.0, edges=[], found=False)


def strongest_path(
    adj: dict[str, list[Any]],
    source_id: str,
    target_id: str,
    include_conflict: bool = False,
    max_hops: int = 6,
) -> PathResult:
    """Strongest path maximizing the bottleneck (minimum edge weight) along path (§10.2).

    Uses modified Dijkstra (maximum bottleneck priority).
    """
    if source_id == target_id:
        return PathResult(node_ids=[source_id], total_cost=1.0, edges=[], found=True)

    if source_id not in adj or target_id not in adj:
        return PathResult(node_ids=[], total_cost=0.0, edges=[], found=False)

    # Max-heap priority queue using negative bottleneck weight:
    # (-bottleneck_weight, hops, current_node, path, edges)
    pq: list[tuple[float, int, str, list[str], list[dict[str, Any]]]] = [
        (-1.0, 0, source_id, [source_id], [])
    ]
    best_bottleneck: dict[str, float] = {source_id: 1.0}

    while pq:
        neg_bw, hops, curr, path, edges = heapq.heappop(pq)
        bw = -neg_bw

        if curr == target_id:
            return PathResult(
                node_ids=path,
                total_cost=round(bw, 4),
                edges=edges,
                found=True,
            )

        if hops >= max_hops:
            continue

        if bw < best_bottleneck.get(curr, 0.0):
            continue

        for edge in adj.get(curr, []):
            if edge.status == "ended":
                continue
            if not include_conflict and edge.category == "conflict":
                continue
            if edge.weight <= 0:
                continue

            next_bw = min(bw, edge.weight)
            next_node = edge.target_id

            if next_bw > best_bottleneck.get(next_node, 0.0):
                best_bottleneck[next_node] = next_bw
                next_edge_dict = {
                    "source": curr,
                    "target": next_node,
                    "weight": edge.weight,
                    "category": edge.category,
                    "status": edge.status,
                    "strength": edge.strength,
                    "type_code": edge.type_code,
                    "label": edge.custom_label,
                    "rel_id": getattr(edge, "rel_id", None),
                }
                heapq.heappush(
                    pq,
                    (
                        -next_bw,
                        hops + 1,
                        next_node,
                        path + [next_node],
                        edges + [next_edge_dict],
                    ),
                )

    return PathResult(node_ids=[], total_cost=0.0, edges=[], found=False)


def expand_neighbors(
    adj: dict[str, list[Any]],
    person_id: str,
    exclude_ids: set[str] | list[str],
) -> tuple[set[str], list[dict[str, Any]]]:
    """Return 1st-layer neighbors of `person_id` that are not in `exclude_ids` (§10.3)."""
    exclude_set = set(exclude_ids)
    exclude_set.add(person_id)

    new_nodes: set[str] = set()
    new_edges: list[dict[str, Any]] = []

    for edge in adj.get(person_id, []):
        target = edge.target_id
        if target not in exclude_set:
            new_nodes.add(target)
            new_edges.append(
                {
                    "source": person_id,
                    "target": target,
                    "weight": edge.weight,
                    "category": edge.category,
                    "status": edge.status,
                    "strength": edge.strength,
                    "type_code": edge.type_code,
                    "label": edge.custom_label,
                    "rel_id": getattr(edge, "rel_id", None),
                }
            )

    return new_nodes, new_edges


def closeness_centrality(
    adj: dict[str, list[Any]],
    candidate_ids: Iterable[str] | None = None,
    top_k: int = 10,
    max_hops: int = 4,
) -> list[tuple[str, float]]:
    """Approximate closeness centrality for nodes within max_hops (§10.2).

    Uses BFS inverse-hop summation: harmonic closeness = sum(1.0 / dist).
    """
    targets = list(candidate_ids) if candidate_ids is not None else list(adj.keys())
    scores: list[tuple[str, float]] = []

    for src in targets:
        queue: deque[tuple[str, int]] = deque([(src, 0)])
        visited: dict[str, int] = {src: 0}
        total_harmonic = 0.0

        while queue:
            curr, hops = queue.popleft()
            if hops >= max_hops:
                continue

            for edge in adj.get(curr, []):
                if edge.status == "ended" or edge.weight <= 0:
                    continue
                nxt = edge.target_id
                if nxt not in visited:
                    visited[nxt] = hops + 1
                    total_harmonic += 1.0 / (hops + 1)
                    queue.append((nxt, hops + 1))

        scores.append((src, round(total_harmonic, 4)))

    scores.sort(key=lambda x: x[1], reverse=True)
    return scores[:top_k]


def adamic_adar_index(
    adj: dict[str, list[Any]],
    node_u: str,
    node_v: str,
) -> float:
    """Adamic-Adar score for link prediction (§11.1).

    sum(1.0 / log(degree(w))) for each common active neighbor w.
    """
    neighbors_u = {
        e.target_id for e in adj.get(node_u, []) if e.status != "ended" and e.weight > 0
    }
    neighbors_v = {
        e.target_id for e in adj.get(node_v, []) if e.status != "ended" and e.weight > 0
    }

    common = neighbors_u.intersection(neighbors_v)
    score = 0.0
    for w in common:
        deg = sum(1 for e in adj.get(w, []) if e.status != "ended" and e.weight > 0)
        if deg > 1:
            score += 1.0 / math.log(deg)

    return round(score, 4)


def detect_communities(
    adj: dict[str, list[Any]],
    resolution: float = 1.0,
) -> dict[str, int]:
    """Detect communities using NetworkX Louvain or label propagation (§10.2).

    Lazily imports networkx to keep base memory overhead low.
    Returns map of node_id -> community_id (int).
    """
    import networkx as nx

    g = nx.Graph()
    for u, edges in adj.items():
        g.add_node(u)
        for e in edges:
            if e.status != "ended" and e.weight > 0:
                # Add undirected edge with weight
                g.add_edge(u, e.target_id, weight=e.weight)

    if g.number_of_nodes() == 0:
        return {}

    try:
        from networkx.algorithms.community import louvain_communities

        communities = louvain_communities(g, resolution=resolution, seed=42)
    except (ImportError, AttributeError):
        from networkx.algorithms.community import label_propagation_communities

        communities = label_propagation_communities(g)

    result: dict[str, int] = {}
    for comm_id, members in enumerate(communities):
        for node in members:
            result[str(node)] = comm_id

    return result


def closeness_from(
    adj: dict[str, list[Any]],
    src: str,
    max_hops: int = 4,
) -> dict[str, float]:
    r"""Strongest positive path product from `src` to all reachable nodes within `max_hops` (§10.2).

    Only positive edges (category != 'conflict', status != 'ended', weight > 0).
    Path strength is the product of edge weights: \prod w (0.0 to 1.0).
    Returns map of node_id -> product along strongest path.
    """
    if src not in adj:
        return {}

    # Max-heap priority queue using negative product: (-prod, hops, node_id)
    pq: list[tuple[float, int, str]] = [(-1.0, 0, src)]
    best_prod: dict[str, float] = {src: 1.0}

    while pq:
        neg_p, hops, curr = heapq.heappop(pq)
        p = -neg_p

        if p < best_prod.get(curr, 0.0) - 1e-9:
            continue

        if hops >= max_hops:
            continue

        for edge in adj.get(curr, []):
            if edge.status == "ended" or edge.category == "conflict" or edge.weight <= 0:
                continue

            target = edge.target_id
            new_p = p * edge.weight
            new_hops = hops + 1

            if new_p > best_prod.get(target, 0.0) + 1e-9:
                best_prod[target] = new_p
                heapq.heappush(pq, (-new_p, new_hops, target))

    return {k: round(v, 4) for k, v in best_prod.items()}


def compute_ties_from(
    adj: dict[str, list[Any]],
    src: str,
    hop2_factor: float = 0.5,
) -> dict[str, float]:
    """Strongest positive path product from `src` (<= 2 hops, hop-2 multiplied by 0.5) (§13).

    Tie(T, P):
    - Hop 0: Tie(T, T) = 1.0
    - Hop 1: w1 = edge.weight
    - Hop 2: w1 * w2 * hop2_factor
    Tie(T, P) is the max over all positive paths <= 2 hops.
    """
    if src not in adj:
        return {src: 1.0}

    ties: dict[str, float] = {src: 1.0}

    # Hop 1
    hop1_weights: dict[str, float] = {}
    for e in adj.get(src, []):
        if e.status != "ended" and e.category != "conflict" and e.weight > 0:
            v = e.target_id
            w = float(e.weight)
            if w > hop1_weights.get(v, 0.0):
                hop1_weights[v] = w

    for v, w in hop1_weights.items():
        ties[v] = max(ties.get(v, 0.0), w)

    # Hop 2
    for k, w1 in hop1_weights.items():
        for e2 in adj.get(k, []):
            if e2.status != "ended" and e2.category != "conflict" and e2.weight > 0:
                p = e2.target_id
                if p == src:
                    continue
                w2 = float(e2.weight)
                val = w1 * w2 * hop2_factor
                if val > ties.get(p, 0.0):
                    ties[p] = val

    return {k: round(v, 4) for k, v in ties.items()}


def compute_influence_scores(
    adj: dict[str, list[Any]],
) -> dict[str, float]:
    """Compute raw network influence for each node (§10.2).

    influence(u) = weighted_degree(u) + 0.5 * sum_{v in N_pos(u)} (weighted_degree(v) / max(1, degree(v)))
    """
    from collections import defaultdict

    w_deg: dict[str, float] = defaultdict(float)
    deg: dict[str, int] = defaultdict(int)

    for u, edges in adj.items():
        for e in edges:
            if e.category != "conflict" and e.status != "ended" and e.weight > 0:
                w_deg[u] += float(e.strength)
                deg[u] += 1

    inf: dict[str, float] = {}
    for u in adj.keys():
        neigh_sum = 0.0
        for e in adj.get(u, []):
            if e.category != "conflict" and e.status != "ended" and e.weight > 0:
                v = e.target_id
                neigh_sum += w_deg[v] / max(1, deg[v])
        inf[u] = w_deg[u] + 0.5 * neigh_sum

    return inf


def compute_normalized_influence(
    adj: dict[str, list[Any]],
) -> dict[str, float]:
    """Compute influence normalized to [0.0, 1.0] (§13)."""
    raw = compute_influence_scores(adj)
    if not raw:
        return {}

    max_val = max(raw.values()) if raw else 0.0
    if max_val <= 0.0:
        return {k: 0.0 for k in raw.keys()}

    return {k: round(v / max_val, 4) for k, v in raw.items()}


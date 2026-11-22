from typing import NamedTuple
import pytest

from app.graph.algorithms import (
    adamic_adar_index,
    bfs_ego,
    closeness_centrality,
    detect_communities,
    dijkstra_shortest,
    expand_neighbors,
    strongest_path,
)


class MockEdge(NamedTuple):
    target_id: str
    weight: float
    category: str
    status: str
    strength: int
    type_code: str
    custom_label: str | None = None
    rel_id: str | None = None


@pytest.fixture
def sample_graph():
    """
    Synthetic graph:
    A --- (social, str 4, w 0.8) --- B
    |                                |
    (family, str 5, w 1.0)           (social, str 2, w 0.4)
    |                                |
    C --- (conflict, str 3, w 0.6) - D
    |
    (business, str 1, w 0.2, ended)
    |
    E
    """
    adj = {
        "A": [
            MockEdge("B", 0.8, "social", "active", 4, "friend", rel_id="e_ab"),
            MockEdge("C", 1.0, "family", "active", 5, "brother", rel_id="e_ac"),
        ],
        "B": [
            MockEdge("A", 0.8, "social", "active", 4, "friend", rel_id="e_ab"),
            MockEdge("D", 0.4, "social", "active", 2, "acquaintance", rel_id="e_bd"),
        ],
        "C": [
            MockEdge("A", 1.0, "family", "active", 5, "brother", rel_id="e_ac"),
            MockEdge("D", 0.6, "conflict", "active", 3, "rival", rel_id="e_cd"),
            MockEdge("E", 0.0, "business", "ended", 1, "ex_partner", rel_id="e_ce"),
        ],
        "D": [
            MockEdge("B", 0.4, "social", "active", 2, "acquaintance", rel_id="e_bd"),
            MockEdge("C", 0.6, "conflict", "active", 3, "rival", rel_id="e_cd"),
        ],
        "E": [
            MockEdge("C", 0.0, "business", "ended", 1, "ex_partner", rel_id="e_ce"),
        ],
    }
    return adj


def test_bfs_ego_depth_1(sample_graph):
    res = bfs_ego(sample_graph, "A", depth=1)
    assert res.node_ids == {"A", "B", "C"}
    assert len(res.edges) == 2
    assert not res.truncated


def test_bfs_ego_depth_2_filters(sample_graph):
    # Depth 2 from A reaches B, C, D (E is ended, so omitted by default)
    res = bfs_ego(sample_graph, "A", depth=2, include_ended=False)
    assert res.node_ids == {"A", "B", "C", "D"}

    # Include ended adds E
    res_ended = bfs_ego(sample_graph, "A", depth=2, include_ended=True)
    assert "E" in res_ended.node_ids

    # Filter by category: only family
    res_fam = bfs_ego(sample_graph, "A", depth=2, categories={"family"})
    assert res_fam.node_ids == {"A", "C"}

    # Filter min_strength >= 4
    res_str = bfs_ego(sample_graph, "A", depth=2, min_strength=4)
    assert res_str.node_ids == {"A", "B", "C"}


def test_bfs_ego_truncation(sample_graph):
    res = bfs_ego(sample_graph, "A", depth=2, max_nodes=2)
    assert len(res.node_ids) == 2
    assert "A" in res.node_ids
    assert res.truncated is True


def test_dijkstra_shortest_path(sample_graph):
    # Path from A to D:
    # Route 1: A -> B -> D (cost = 1/0.8 + 1/0.4 = 1.25 + 2.5 = 3.75)
    # Route 2: A -> C -> D (cost = 1/1.0 + 1/0.6 = 1.0 + 1.666 = 2.666), but C->D is conflict!

    # By default, conflict is excluded, so it must take A -> B -> D
    res_no_conflict = dijkstra_shortest(sample_graph, "A", "D", include_conflict=False)
    assert res_no_conflict.found is True
    assert res_no_conflict.node_ids == ["A", "B", "D"]
    assert res_no_conflict.total_cost == 3.75

    # If conflict is included, route via C is shorter
    res_with_conflict = dijkstra_shortest(sample_graph, "A", "D", include_conflict=True)
    assert res_with_conflict.found is True
    assert res_with_conflict.node_ids == ["A", "C", "D"]
    assert res_with_conflict.total_cost < 3.0


def test_dijkstra_unreachable(sample_graph):
    # E has only ended relationship to C, so it is unreachable
    res = dijkstra_shortest(sample_graph, "A", "E")
    assert res.found is False
    assert res.node_ids == []


def test_strongest_path(sample_graph):
    # Path from A to D without conflict: A -> B -> D (bottleneck min(0.8, 0.4) = 0.4)
    res = strongest_path(sample_graph, "A", "D", include_conflict=False)
    assert res.found is True
    assert res.node_ids == ["A", "B", "D"]
    assert res.total_cost == 0.4

    # With conflict: A -> C -> D has bottleneck min(1.0, 0.6) = 0.6, stronger than 0.4!
    res_conf = strongest_path(sample_graph, "A", "D", include_conflict=True)
    assert res_conf.found is True
    assert res_conf.node_ids == ["A", "C", "D"]
    assert res_conf.total_cost == 0.6


def test_expand_neighbors(sample_graph):
    # From A, neighbors are B and C
    nodes, edges = expand_neighbors(sample_graph, "A", exclude_ids={"B"})
    assert nodes == {"C"}
    assert len(edges) == 1
    assert edges[0]["target"] == "C"


def test_closeness_centrality(sample_graph):
    # In active graph (excluding ended E):
    # A has connections to B and C
    # C has connection to A and D (if conflict counted in active edges)
    scores = closeness_centrality(sample_graph, top_k=3)
    assert len(scores) == 3
    node_ids = [s[0] for s in scores]
    assert "A" in node_ids or "C" in node_ids


def test_adamic_adar_index(sample_graph):
    # A and D have common neighbor B (and C via conflict)
    score = adamic_adar_index(sample_graph, "A", "D")
    assert score > 0.0


def test_detect_communities(sample_graph):
    comms = detect_communities(sample_graph)
    assert isinstance(comms, dict)
    assert "A" in comms
    assert "B" in comms
    assert "C" in comms
    assert "D" in comms

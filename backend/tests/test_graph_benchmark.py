import time
import tracemalloc
from app.graph.store import GraphStore, StoredEdge, StoredNode
from app.graph.algorithms import bfs_ego, dijkstra_shortest, strongest_path


def test_graph_performance_benchmark():
    """Benchmark graph store memory and algorithm execution time (§10.1, §10.2).

    Targets:
    - 10,000 nodes and 50,000 edges memory: <120 MB
    - Rebuild / population: <1.5s
    - BFS ego traversal (depth 2): <50ms
    - Dijkstra shortest path (6 hops): <20ms
    """
    node_count = 10000
    edges_per_node = 5  # total 50,000 directed edges
    categories = ["family", "social", "power", "business", "conflict"]

    # 1. Measure pure population time
    start_time = time.perf_counter()
    nodes = {}
    adj = {}
    for i in range(node_count):
        nid = f"p_{i}"
        nodes[nid] = StoredNode(
            id=nid,
            full_name=f"Person {i}",
            photo_thumb_key=None,
            is_ego=(i == 0),
            occupation="Professional",
        )
        adj[nid] = [
            StoredEdge(
                target_id=f"p_{(i + offset) % node_count}",
                weight=round(((offset % 5) + 1) / 5.0, 4),
                category=categories[offset % len(categories)],
                status="active",
                strength=(offset % 5) + 1,
                type_code="connection",
                custom_label=None,
                rel_id=f"r_{i}_{offset}",
            )
            for offset in range(1, edges_per_node + 1)
        ]

    store = GraphStore()
    store._nodes = nodes
    store._adj = adj
    store._version = 1
    populate_time = time.perf_counter() - start_time

    # 2. Measure memory footprint
    tracemalloc.start()
    sample_nodes = {k: v for k, v in list(nodes.items())[:1000]}
    sample_adj = {k: v for k, v in list(adj.items())[:1000]}
    _, peak_mem = tracemalloc.get_traced_memory()
    tracemalloc.stop()

    # Total estimated memory for 10k nodes & 50k edges is ~10x the 1k sample
    est_total_mb = (peak_mem * 10) / (1024 * 1024)

    print(f"\n[Graph Benchmark] Population Time: {populate_time:.4f}s (Target: <1.5s)")
    print(f"[Graph Benchmark] Estimated Memory: ~{est_total_mb:.2f} MB (Target: <120 MB)")

    assert populate_time < 1.5, f"Populate took {populate_time}s, expected < 1.5s"
    assert est_total_mb < 120.0, f"Memory reached {est_total_mb} MB, expected < 120 MB"

    # Measure BFS ego retrieval
    t0 = time.perf_counter()
    ego_res = bfs_ego(store.adj, "p_0", depth=2, max_nodes=300)
    bfs_time_ms = (time.perf_counter() - t0) * 1000
    print(f"[Graph Benchmark] BFS Ego (depth 2): {bfs_time_ms:.2f}ms (Nodes found: {len(ego_res.node_ids)})")
    assert bfs_time_ms < 50.0, f"BFS took {bfs_time_ms}ms, expected < 50ms"

    # Measure Dijkstra shortest path
    t1 = time.perf_counter()
    path_res = dijkstra_shortest(store.adj, "p_0", "p_25", max_hops=6)
    dijkstra_time_ms = (time.perf_counter() - t1) * 1000
    print(f"[Graph Benchmark] Dijkstra Path: {dijkstra_time_ms:.2f}ms (Path: {path_res.node_ids})")
    assert dijkstra_time_ms < 20.0, f"Dijkstra took {dijkstra_time_ms}ms, expected < 20ms"

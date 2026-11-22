"""In-memory GraphStore with version check and fast adjacency lookup (§10.1).

Stores persons as nodes and relationships as bidirectional weighted edges.
Automatically rebuilds when database sync_seq changes.
Target rebuild: <1.5s for 10k nodes / 50k edges. Memory: <120MB.
"""

import threading
import time
from typing import Any, NamedTuple

from fastapi import Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.db import get_db

from app.core.constants import (
    GRAPH_CACHE_TTL_SECONDS,
    GRAPH_RELATION_STATUS_FACTORS,
)


class StoredNode(NamedTuple):
    id: str
    full_name: str
    photo_thumb_key: str | None
    is_ego: bool
    occupation: str | None


class StoredEdge(NamedTuple):
    target_id: str
    weight: float  # effective weight w = (strength / 5.0) * status_factor
    category: str  # family, social, power, business, conflict
    status: str  # active, strained, ended
    strength: int  # 1..5
    type_code: str
    custom_label: str | None
    rel_id: str


class GraphStore:
    """In-memory graph adjacency store (§10.1).

    Uses slots and lightweight NamedTuples for ultra-low memory footprint.
    Cached TTL check avoids hammering the database on every query.
    """

    __slots__ = (
        "_nodes",
        "_adj",
        "_version",
        "_last_check",
        "_lock",
    )

    def __init__(self) -> None:
        self._nodes: dict[str, StoredNode] = {}
        self._adj: dict[str, list[StoredEdge]] = {}
        self._version: int = -1
        self._last_check: float = 0.0
        self._lock = threading.Lock()

    @property
    def version(self) -> int:
        return self._version

    @property
    def node_count(self) -> int:
        return len(self._nodes)

    @property
    def edge_count(self) -> int:
        # Each undirected relationship is stored as 2 directed edges
        return sum(len(edges) for edges in self._adj.values()) // 2

    @property
    def nodes(self) -> dict[str, StoredNode]:
        return self._nodes

    @property
    def adj(self) -> dict[str, list[StoredEdge]]:
        return self._adj

    def get_node(self, node_id: str) -> StoredNode | None:
        return self._nodes.get(node_id)

    def get_neighbors(self, node_id: str) -> list[StoredEdge]:
        return self._adj.get(node_id, [])

    def get_max_sync_seq(self, db: Session) -> int:
        """Query highest sync_seq across persons and relationships tables."""
        stmt = text(
            """
            SELECT COALESCE(MAX(m), 0) FROM (
                SELECT MAX(sync_seq) AS m FROM persons
                UNION ALL
                SELECT MAX(sync_seq) AS m FROM relationships
            ) AS sub;
            """
        )
        result = db.execute(stmt).scalar()
        return int(result) if result is not None else 0

    def rebuild(self, db: Session) -> None:
        """Full rebuild of the graph from the database in a single pass.

        Loads:
        1. All active relation_types for inverse lookup.
        2. All active persons as nodes.
        3. All active relationships as weighted edges.
        """
        with self._lock:
            # 1. Relation types inverse map
            rt_stmt = text("SELECT code, inverse_code, is_symmetric FROM relation_types;")
            rt_rows = db.execute(rt_stmt).fetchall()
            inverse_map: dict[str, str] = {}
            for row in rt_rows:
                code, inv_code, is_sym = row[0], row[1], row[2]
                inverse_map[code] = inv_code if inv_code else code

            # 2. Persons
            p_stmt = text(
                """
                SELECT id::text, full_name, photo_thumb_key, is_self, occupation
                FROM persons
                WHERE deleted_at IS NULL;
                """
            )
            p_rows = db.execute(p_stmt).fetchall()
            new_nodes: dict[str, StoredNode] = {}
            new_adj: dict[str, list[StoredEdge]] = {}

            for row in p_rows:
                pid, name, thumb, is_self, occ = row[0], row[1], row[2], bool(row[3]), row[4]
                new_nodes[pid] = StoredNode(
                    id=pid,
                    full_name=name,
                    photo_thumb_key=thumb,
                    is_ego=is_self,
                    occupation=occ,
                )
                new_adj[pid] = []

            # 3. Relationships
            r_stmt = text(
                """
                SELECT id::text, person_a_id::text, person_b_id::text, category,
                       type_code, strength, status, custom_label
                FROM relationships
                WHERE deleted_at IS NULL;
                """
            )
            r_rows = db.execute(r_stmt).fetchall()

            for row in r_rows:
                rel_id, p_a, p_b, cat, code, strength, status, label = (
                    row[0],
                    row[1],
                    row[2],
                    row[3],
                    row[4],
                    int(row[5]),
                    row[6],
                    row[7],
                )

                # Skip if either node doesn't exist or is deleted
                if p_a not in new_nodes or p_b not in new_nodes:
                    continue

                status_factor = GRAPH_RELATION_STATUS_FACTORS.get(status, 1.0)
                effective_weight = round((strength / 5.0) * status_factor, 4)

                # a -> b (forward direction)
                new_adj[p_a].append(
                    StoredEdge(
                        target_id=p_b,
                        weight=effective_weight,
                        category=cat,
                        status=status,
                        strength=strength,
                        type_code=code,
                        custom_label=label,
                        rel_id=rel_id,
                    )
                )

                # b -> a (reverse direction with inverse role)
                inv_code = inverse_map.get(code, code)
                new_adj[p_b].append(
                    StoredEdge(
                        target_id=p_a,
                        weight=effective_weight,
                        category=cat,
                        status=status,
                        strength=strength,
                        type_code=inv_code,
                        custom_label=label,
                        rel_id=rel_id,
                    )
                )

            # Atomic swap
            self._nodes = new_nodes
            self._adj = new_adj
            self._version = self.get_max_sync_seq(db)
            self._last_check = time.monotonic()

    def ensure_fresh(self, db: Session, force: bool = False) -> None:
        """Check if graph is fresh within TTL, otherwise re-check version and rebuild if needed."""
        now = time.monotonic()
        if not force and (now - self._last_check) < GRAPH_CACHE_TTL_SECONDS and self._version >= 0:
            return

        self._last_check = now
        current_seq = self.get_max_sync_seq(db)
        if current_seq != self._version or not self._nodes:
            self.rebuild(db)

    def get_ego_id(self) -> str | None:
        """Return the person ID of the Ego node (is_self=True) if present."""
        for nid, node in self._nodes.items():
            if node.is_ego:
                return nid
        return None


# Global singleton instance
_graph_store: GraphStore = GraphStore()


def get_graph_store() -> GraphStore:
    """Return the global GraphStore instance."""
    return _graph_store


def get_graph(db: Session = Depends(get_db)) -> GraphStore:
    """FastAPI helper to retrieve a fresh GraphStore."""
    store = get_graph_store()
    store.ensure_fresh(db)
    return store

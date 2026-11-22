"""Shared decision context builder with per-request caching (§13, T12.1).

Computes and caches:
1. closeness(P): strongest positive path product from owner to P (<= 4 hops).
2. Tie(T, P): strongest positive path product from T to P (<= 2 hops, hop-2 * 0.5).
3. influence_norm(P): network influence normalized to [0.0, 1.0].
4. reliability_norm(P): commitment reliability in [0.0, 1.0] (default 0.5 if n < 3).
5. owner_circle: set of persons with closeness >= 0.20.
"""

from datetime import UTC, datetime
from typing import Any
import uuid

from sqlalchemy.orm import Session

from app.core.constants import (
    DEFAULT_RELIABILITY_NORM,
    GRAPH_CLOSENESS_MAX_HOPS,
    METRIC_MIN_SAMPLE_SIZE,
    OWNER_CIRCLE_CLOSENESS_THRESHOLD,
    TIE_HOP2_FACTOR,
)
from app.graph.algorithms import (
    closeness_from,
    compute_normalized_influence,
    compute_ties_from,
)
from app.graph.store import GraphStore
from app.models.note import Note
from app.models.person import Person
from app.schemas.decision import DecisionPersonInfo


class DecisionContext:
    """Per-request shared context providing fast cached graph metrics and lookups (§13)."""

    def __init__(self, db: Session, store: GraphStore):
        self.db = db
        self.store = store
        store.ensure_fresh(db)
        self.ego_id = store.get_ego_id()
        self.ego_id_str: str | None = str(self.ego_id) if self.ego_id else None

        # Lazy caches
        self._closeness_map: dict[str, float] | None = None
        self._owner_circle: set[str] | None = None
        self._tie_cache: dict[str, dict[str, float]] = {}
        self._influence_norm_map: dict[str, float] | None = None
        self._reliability_cache: dict[str, float] = {}
        self._db_persons: dict[str, Person] = {}

    def get_closeness_map(self) -> dict[str, float]:
        """Return entire closeness map from owner to all reachable positive nodes."""
        if self._closeness_map is None:
            if not self.ego_id_str:
                self._closeness_map = {}
            else:
                self._closeness_map = closeness_from(
                    self.store._adj,
                    self.ego_id_str,
                    max_hops=GRAPH_CLOSENESS_MAX_HOPS,
                )
        return self._closeness_map

    def get_closeness(self, person_id: str | uuid.UUID) -> float:
        """Strongest positive path product from owner to P (<= 4 hops)."""
        pid_str = str(person_id)
        if pid_str == self.ego_id_str:
            return 1.0
        c_map = self.get_closeness_map()
        return c_map.get(pid_str, 0.0)

    def get_owner_circle(self) -> set[str]:
        """Set of person IDs in owner's circle (closeness >= 0.20)."""
        if self._owner_circle is None:
            c_map = self.get_closeness_map()
            self._owner_circle = {
                pid
                for pid, score in c_map.items()
                if score >= OWNER_CIRCLE_CLOSENESS_THRESHOLD and pid != self.ego_id_str
            }
        return self._owner_circle

    def get_ties_from(self, target_id: str | uuid.UUID) -> dict[str, float]:
        """Return all Tie(target, P) scores (<= 2 hops)."""
        t_str = str(target_id)
        if t_str not in self._tie_cache:
            self._tie_cache[t_str] = compute_ties_from(
                self.store._adj,
                t_str,
                hop2_factor=TIE_HOP2_FACTOR,
            )
        return self._tie_cache[t_str]

    def get_tie(self, target_id: str | uuid.UUID, person_id: str | uuid.UUID) -> float:
        """Strongest positive path product from T to P (<= 2 hops, hop-2 * 0.5)."""
        t_str = str(target_id)
        p_str = str(person_id)
        if t_str == p_str:
            return 1.0
        ties = self.get_ties_from(t_str)
        return ties.get(p_str, 0.0)

    def get_influence_norm_map(self) -> dict[str, float]:
        """Return influence normalized across all graph nodes to [0.0, 1.0]."""
        if self._influence_norm_map is None:
            self._influence_norm_map = compute_normalized_influence(self.store._adj)
        return self._influence_norm_map

    def get_influence_norm(self, person_id: str | uuid.UUID) -> float:
        """Normalized influence for person in [0.0, 1.0]."""
        pid_str = str(person_id)
        inf_map = self.get_influence_norm_map()
        return inf_map.get(pid_str, 0.0)

    def get_reliability_norm(self, person_id: str | uuid.UUID) -> float:
        """Commitment reliability in [0.0, 1.0] (default 0.5 if sample size < 3)."""
        pid_str = str(person_id)
        if pid_str in self._reliability_cache:
            return self._reliability_cache[pid_str]

        today = datetime.now(UTC).date()
        notes = (
            self.db.query(Note)
            .filter(
                Note.person_id == uuid.UUID(pid_str),
                Note.deleted_at.is_(None),
                Note.category.in_(["followup", "money"]),
                Note.due_date.is_not(None),
            )
            .all()
        )

        kept = 0
        broken = 0
        for n in notes:
            if n.is_resolved:
                if n.resolved_at and n.due_date:
                    if n.resolved_at.date() <= n.due_date:
                        kept += 1
                    else:
                        broken += 1
                else:
                    kept += 1
            else:
                if n.due_date and n.due_date < today:
                    broken += 1

        n_samples = kept + broken
        if n_samples < METRIC_MIN_SAMPLE_SIZE:
            rel = DEFAULT_RELIABILITY_NORM
        else:
            rel = round((kept + 1) / (kept + broken + 2), 4)

        self._reliability_cache[pid_str] = rel
        return rel

    def get_person(self, person_id: str | uuid.UUID) -> Person | None:
        """Cached database person lookup."""
        pid_str = str(person_id)
        if pid_str not in self._db_persons:
            p = (
                self.db.query(Person)
                .filter(Person.id == uuid.UUID(pid_str), Person.deleted_at.is_(None))
                .first()
            )
            if p:
                self._db_persons[pid_str] = p
        return self._db_persons.get(pid_str)

    def get_person_info(self, person_id: str | uuid.UUID) -> DecisionPersonInfo:
        """Standardized person summary info for decision outputs."""
        pid_str = str(person_id)
        st_node = self.store._nodes.get(pid_str)
        if st_node:
            return DecisionPersonInfo(
                id=pid_str,
                full_name=st_node.full_name,
                occupation=st_node.occupation,
                photo_thumb_url=None,
                is_ego=st_node.is_ego,
            )

        db_p = self.get_person(person_id)
        if db_p:
            return DecisionPersonInfo(
                id=pid_str,
                full_name=db_p.full_name,
                occupation=db_p.occupation,
                photo_thumb_url=None,
                is_ego=db_p.is_self,
            )

        return DecisionPersonInfo(
            id=pid_str,
            full_name="Unknown Person",
            occupation=None,
            photo_thumb_url=None,
            is_ego=False,
        )

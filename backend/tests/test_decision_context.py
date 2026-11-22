"""Unit tests for shared decision context builder (§13, T12.1)."""

from datetime import UTC, date, datetime
import uuid
import pytest
from sqlalchemy.orm import Session

from app.core.db import SessionLocal
from app.graph.store import GraphStore, get_graph_store
from app.models.note import Note
from app.models.person import Person
from app.models.relationship import Relationship
from app.models.user import User
from app.services.decision.context import DecisionContext


@pytest.fixture(autouse=True)
def clean_db():
    store = get_graph_store()
    store._version = -1
    store._last_check = 0.0

    db = SessionLocal()
    try:
        db.query(Note).delete()
        db.query(Relationship).delete()
        db.query(Person).delete()
        db.query(User).delete()
        db.commit()
    finally:
        db.close()


def test_decision_context_metrics_and_caching():
    """Verify closeness, Tie, influence_norm, reliability_norm, and caching (§13)."""
    db = SessionLocal()
    try:
        # Build small graph:
        # Ego (Owner) ---friend (str=5, w=1.0)---> A
        # A ---friend (str=4, w=0.8)---> B
        # B ---colleague (str=3, w=0.6)---> C
        # Ego ---conflict (str=5)---> D (Conflict edge should be ignored in closeness)
        ego = Person(id=uuid.uuid4(), full_name="Owner Ego", is_self=True, search_text="owner")
        p_a = Person(id=uuid.uuid4(), full_name="Alice", search_text="alice")
        p_b = Person(id=uuid.uuid4(), full_name="Bob", search_text="bob")
        p_c = Person(id=uuid.uuid4(), full_name="Charlie", search_text="charlie")
        p_d = Person(id=uuid.uuid4(), full_name="David", search_text="david")
        db.add_all([ego, p_a, p_b, p_c, p_d])
        db.commit()

        def make_rel(p1, p2, cat, code, strength, status="active"):
            u, v = (p1.id, p2.id) if p1.id < p2.id else (p2.id, p1.id)
            return Relationship(
                id=uuid.uuid4(),
                person_a_id=u,
                person_b_id=v,
                category=cat,
                type_code=code,
                strength=strength,
                status=status,
            )

        r1 = make_rel(ego, p_a, "social", "friend", 5)       # w = 1.0
        r2 = make_rel(p_a, p_b, "social", "friend", 4)       # w = 0.8
        r3 = make_rel(p_b, p_c, "power", "colleague", 3)     # w = 0.6
        r_conf = make_rel(ego, p_d, "conflict", "rival", 5)  # conflict
        db.add_all([r1, r2, r3, r_conf])
        db.commit()

        # Add notes for Alice (kept=2, broken=1 -> n=3 -> (2+1)/(3+2) = 3/5 = 0.6)
        n1 = Note(
            id=uuid.uuid4(),
            person_id=p_a.id,
            category="followup",
            priority="normal",
            body="Task 1",
            due_date=date(2026, 1, 10),
            is_resolved=True,
            resolved_at=datetime(2026, 1, 8, 12, 0, 0, tzinfo=UTC),
            rank_ts=datetime.now(UTC),
            search_text="t1",
        )
        n2 = Note(
            id=uuid.uuid4(),
            person_id=p_a.id,
            category="money",
            priority="normal",
            body="Task 2",
            due_date=date(2026, 1, 15),
            is_resolved=True,
            resolved_at=datetime(2026, 1, 12, 12, 0, 0, tzinfo=UTC),
            rank_ts=datetime.now(UTC),
            search_text="t2",
        )
        n3 = Note(
            id=uuid.uuid4(),
            person_id=p_a.id,
            category="followup",
            priority="normal",
            body="Task 3",
            due_date=date(2025, 1, 1),  # Overdue & unresolved -> broken
            is_resolved=False,
            rank_ts=datetime.now(UTC),
            search_text="t3",
        )
        db.add_all([n1, n2, n3])
        db.commit()

        store = get_graph_store()
        store._last_check = 0.0

        ctx = DecisionContext(db=db, store=store)

        # 1. Closeness
        # Ego to self = 1.0
        assert ctx.get_closeness(ego.id) == 1.0
        # Ego -> A: hop 1, w = 1.0 -> closeness = 1.0
        assert ctx.get_closeness(p_a.id) == 1.0
        # Ego -> A -> B: hop 2, 1.0 * 0.8 = 0.8
        assert ctx.get_closeness(p_b.id) == 0.8
        # Ego -> A -> B -> C: hop 3, 1.0 * 0.8 * 0.6 = 0.48
        assert ctx.get_closeness(p_c.id) == 0.48
        # Ego -> D: conflict edge -> closeness = 0.0
        assert ctx.get_closeness(p_d.id) == 0.0

        # 2. Owner Circle (closeness >= 0.20, excluding ego)
        circle = ctx.get_owner_circle()
        assert str(p_a.id) in circle
        assert str(p_b.id) in circle
        assert str(p_c.id) in circle
        assert str(p_d.id) not in circle
        assert str(ego.id) not in circle

        # 3. Tie from A:
        # Tie(A, A) = 1.0
        assert ctx.get_tie(p_a.id, p_a.id) == 1.0
        # Tie(A, B): 1-hop direct, w = 0.8
        assert ctx.get_tie(p_a.id, p_b.id) == 0.8
        # Tie(A, C): 2-hop A -> B -> C: w1=0.8, w2=0.6, val = 0.8 * 0.6 * 0.5 = 0.24
        assert ctx.get_tie(p_a.id, p_c.id) == 0.24
        # Tie(A, D): unreachable -> 0.0
        assert ctx.get_tie(p_a.id, p_d.id) == 0.0

        # 4. Influence norm
        inf_a = ctx.get_influence_norm(p_a.id)
        inf_d = ctx.get_influence_norm(p_d.id)
        assert 0.0 <= inf_a <= 1.0
        assert inf_a > inf_d

        # 5. Reliability norm
        # Alice has n=3 (kept=2, broken=1) -> 3/5 = 0.6
        rel_a = ctx.get_reliability_norm(p_a.id)
        assert rel_a == 0.6
        # Bob has n=0 (<3) -> default 0.5
        rel_b = ctx.get_reliability_norm(p_b.id)
        assert rel_b == 0.5

        # 6. Verify caching
        # Directly check internal cache dicts
        assert str(p_a.id) in ctx._reliability_cache
        assert str(p_a.id) in ctx._tie_cache
        assert ctx._closeness_map is not None
        assert ctx._owner_circle is not None
    finally:
        db.close()

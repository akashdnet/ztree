import uuid
import pytest
from app.core.db import SessionLocal
from app.graph.store import GraphStore, get_graph_store, get_graph
from app.models.person import Person
from app.models.relationship import Relationship
from app.models.relation_type import RelationType


def test_graph_store_initialization():
    store = GraphStore()
    assert store.version == -1
    assert store.node_count == 0
    assert store.edge_count == 0
    assert store.nodes == {}
    assert store.adj == {}


def test_graph_store_rebuild_and_ensure_fresh():
    db = SessionLocal()
    try:
        # Clean test tables
        db.query(Relationship).delete()
        db.query(Person).delete()
        db.commit()

        # Setup test persons
        p1 = Person(
            id=uuid.uuid4(),
            full_name="Abdur Rahim",
            is_self=False,
            occupation="Teacher",
            search_text="abdur rahim",
        )
        p2 = Person(
            id=uuid.uuid4(),
            full_name="Karim Ullah",
            is_self=False,
            occupation="Doctor",
            search_text="karim ullah",
        )
        db.add_all([p1, p2])
        db.commit()

        # Setup relation type if not exists
        rt = db.query(RelationType).filter_by(code="friend").first()
        if not rt:
            rt = RelationType(
                code="friend",
                category="social",
                label_bn="বন্ধু",
                label_en="Friend",
                is_symmetric=True,
                default_strength=3,
            )
            db.add(rt)
            db.commit()

        # Canonical order for relationship
        p_a_id, p_b_id = (p1.id, p2.id) if p1.id < p2.id else (p2.id, p1.id)
        rel = Relationship(
            id=uuid.uuid4(),
            person_a_id=p_a_id,
            person_b_id=p_b_id,
            category="social",
            type_code="friend",
            strength=4,
            status="active",
            search_text="friend",
        )
        db.add(rel)
        db.commit()

        store = GraphStore()
        store.rebuild(db)

        assert store.node_count >= 2
        assert store.edge_count >= 1

        node1 = store.get_node(str(p1.id))
        assert node1 is not None
        assert node1.full_name == "Abdur Rahim"
        assert node1.occupation == "Teacher"

        # Verify bidirectional edges
        p1_edges = store.get_neighbors(str(p1.id))
        assert any(e.target_id == str(p2.id) for e in p1_edges)
        target_edge = [e for e in p1_edges if e.target_id == str(p2.id)][0]
        assert target_edge.category == "social"
        assert target_edge.strength == 4
        assert target_edge.status == "active"
        # effective weight: round(4/5 * 1.0, 4) = 0.8
        assert target_edge.weight == 0.8

        p2_edges = store.get_neighbors(str(p2.id))
        assert any(e.target_id == str(p1.id) for e in p2_edges)

        # Test ensure_fresh caching
        last_check = store._last_check
        store.ensure_fresh(db)
        assert store._last_check == last_check  # Within TTL, no query executed

        # FastAPI dependency helper
        fastapi_store = get_graph(db)
        assert fastapi_store is not None
        assert fastapi_store.node_count >= 2
    finally:
        db.close()

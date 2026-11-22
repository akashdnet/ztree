"""Tests for community auto-clusters and stress clusters (§12.2.3, §12.3.7)."""

import uuid
from datetime import UTC, datetime
import pytest
from fastapi.testclient import TestClient

from app.core.db import SessionLocal
from app.core.deps import limiter
from app.core.security import create_access_token
from app.main import app
from app.models.group import FamilyGroup, GroupMember
from app.models.note import Note, NoteMention
from app.models.person import Person
from app.models.relationship import Relationship
from app.models.user import User

client = TestClient(app)


@pytest.fixture(autouse=True)
def clean_db():
    limiter.enabled = False
    from app.graph.store import get_graph_store

    store = get_graph_store()
    store._version = -1
    store._last_check = 0.0

    db = SessionLocal()
    try:
        db.query(NoteMention).delete()
        db.query(Note).delete()
        db.query(GroupMember).delete()
        db.query(FamilyGroup).delete()
        db.query(Relationship).delete()
        db.query(Person).delete()
        db.query(User).delete()
        db.commit()
    finally:
        db.close()


def create_auth_headers():
    db = SessionLocal()
    try:
        user = User(
            username=f"owner_{uuid.uuid4().hex[:6]}",
            password_hash="test_hash",
        )
        db.add(user)
        db.commit()
        token = create_access_token(user.id, user.username)
        return {"Authorization": f"Bearer {token}"}
    finally:
        db.close()


def test_auto_cluster_suggestions():
    """Verify auto-cluster suggestions and suppression when already covered by a group."""
    headers = create_auth_headers()
    db = SessionLocal()
    try:
        p1 = Person(id=uuid.uuid4(), full_name="Cluster Member 1", search_text="member 1")
        p2 = Person(id=uuid.uuid4(), full_name="Cluster Member 2", search_text="member 2")
        p3 = Person(id=uuid.uuid4(), full_name="Cluster Member 3", search_text="member 3")
        p4 = Person(id=uuid.uuid4(), full_name="Cluster Member 4", search_text="member 4")
        db.add_all([p1, p2, p3, p4])
        db.commit()

        # Connect them in a strong clique
        pairs = [(p1.id, p2.id), (p2.id, p3.id), (p3.id, p4.id), (p1.id, p4.id), (p1.id, p3.id)]
        for a, b in pairs:
            u, v = (a, b) if a < b else (b, a)
            r = Relationship(
                id=uuid.uuid4(),
                person_a_id=u,
                person_b_id=v,
                category="social",
                type_code="friend",
                strength=4,
                status="active",
            )
            db.add(r)
        db.commit()

        from app.graph.store import get_graph_store
        get_graph_store()._last_check = 0.0

        # Initial check: no group exists -> auto cluster suggested
        res = client.get("/api/v1/intel/alerts", headers=headers)
        assert res.status_code == 200, res.text
        data = res.json()

        assert len(data["auto_clusters"]) >= 1
        cluster = data["auto_clusters"][0]
        assert cluster["size"] == 4
        assert cluster["suggested_kind"] == "friend_gang"
        assert cluster["coverage_ratio"] == 0.0

        # Now create a group covering 3 out of 4 (75% >= 70%)
        gid = uuid.uuid4()
        grp = FamilyGroup(
            id=gid,
            root_group_id=gid,
            name="Existing Gang",
            kind="friend_gang",
        )
        db.add(grp)
        db.commit()

        gm1 = GroupMember(id=uuid.uuid4(), group_id=grp.id, root_group_id=grp.id, person_id=p1.id)
        gm2 = GroupMember(id=uuid.uuid4(), group_id=grp.id, root_group_id=grp.id, person_id=p2.id)
        gm3 = GroupMember(id=uuid.uuid4(), group_id=grp.id, root_group_id=grp.id, person_id=p3.id)
        db.add_all([gm1, gm2, gm3])
        db.commit()

        get_graph_store()._last_check = 0.0

        # Check again: coverage is now 3/4 = 0.75 >= 0.70 -> should be suppressed
        res2 = client.get("/api/v1/intel/alerts", headers=headers)
        assert res2.status_code == 200
        data2 = res2.json()
        assert len(data2["auto_clusters"]) == 0
    finally:
        db.close()


def test_stress_clusters():
    """Verify stress clusters detection with urgent unresolved and negative notes severity."""
    headers = create_auth_headers()
    db = SessionLocal()
    try:
        pa = Person(id=uuid.uuid4(), full_name="Conflict Person A", search_text="person a")
        pb = Person(id=uuid.uuid4(), full_name="Conflict Person B", search_text="person b")
        pc = Person(id=uuid.uuid4(), full_name="Strained Person C", search_text="person c")
        db.add_all([pa, pb, pc])
        db.commit()

        # A-B conflict edge (strength 4)
        u1, v1 = (pa.id, pb.id) if pa.id < pb.id else (pb.id, pa.id)
        r_conf = Relationship(
            id=uuid.uuid4(),
            person_a_id=u1,
            person_b_id=v1,
            category="conflict",
            type_code="rival",
            strength=4,
            status="active",
        )

        # B-C strained edge (strength 3)
        u2, v2 = (pb.id, pc.id) if pb.id < pc.id else (pc.id, pb.id)
        r_strain = Relationship(
            id=uuid.uuid4(),
            person_a_id=u2,
            person_b_id=v2,
            category="social",
            type_code="friend",
            strength=3,
            status="strained",
        )
        db.add_all([r_conf, r_strain])
        db.commit()

        # Add 1 urgent unresolved note on A
        n1 = Note(
            id=uuid.uuid4(),
            person_id=pa.id,
            body="Urgent crisis between factions",
            priority="urgent",
            category="general",
            is_resolved=False,
            sentiment=0,
            rank_ts=datetime.now(UTC),
            search_text="urgent crisis",
        )

        # Add 1 negative note on B
        n2 = Note(
            id=uuid.uuid4(),
            person_id=pb.id,
            body="Severe fallout and threats made",
            priority="normal",
            category="general",
            is_resolved=True,
            sentiment=-1,
            rank_ts=datetime.now(UTC),
            search_text="fallout threats",
        )
        db.add_all([n1, n2])
        db.commit()

        from app.graph.store import get_graph_store
        get_graph_store()._last_check = 0.0

        res = client.get("/api/v1/intel/stress-clusters", headers=headers)
        assert res.status_code == 200, res.text
        data = res.json()

        assert data["total_clusters"] == 1
        cluster = data["clusters"][0]
        assert cluster["size"] == 3
        # 1 urgent unresolved + 1 negative note = 2 severity
        assert cluster["urgent_unresolved_count"] == 1
        assert cluster["negative_notes_count"] == 1
        assert cluster["severity"] == 2
        assert len(cluster["edges"]) == 2
    finally:
        db.close()

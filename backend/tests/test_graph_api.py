import uuid
import pytest
from fastapi.testclient import TestClient

from app.core.db import SessionLocal
from app.core.deps import limiter
from app.core.security import create_access_token
from app.main import app
from app.models.group import FamilyGroup, GroupMember
from app.models.person import Person
from app.models.relationship import Relationship
from app.models.relation_type import RelationType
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
        db.query(GroupMember).delete()
        db.query(FamilyGroup).delete()
        db.query(Relationship).delete()
        db.query(Person).delete()
        db.query(User).delete()
        db.commit()
    finally:
        db.close()


@pytest.fixture
def auth_headers():
    db = SessionLocal()
    try:
        user = User(
            username="graphowner",
            password_hash="argon2id$fakehash",
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        token = create_access_token(user.id, user.username)
        return {"Authorization": f"Bearer {token}"}
    finally:
        db.close()


@pytest.fixture
def seeded_graph():
    db = SessionLocal()
    try:
        # Seed 3 persons: P1 (Ego/Parent), P2 (Child), P3 (Friend of Child)
        p1 = Person(
            id=uuid.uuid4(),
            full_name="Abdur Rahim",
            is_self=True,
            occupation="Patriarch",
            search_text="abdur rahim",
        )
        p2 = Person(
            id=uuid.uuid4(),
            full_name="Tariq Rahim",
            is_self=False,
            occupation="Engineer",
            search_text="tariq rahim",
        )
        p3 = Person(
            id=uuid.uuid4(),
            full_name="Kamal Pasha",
            is_self=False,
            occupation="Doctor",
            search_text="kamal pasha",
        )
        db.add_all([p1, p2, p3])
        db.commit()

        # Relationships using catalog codes
        # P1 <-> P2: parent/child (strength 5, active)
        a, b = (p1.id, p2.id) if p1.id < p2.id else (p2.id, p1.id)
        rel1 = Relationship(
            id=uuid.uuid4(),
            person_a_id=a,
            person_b_id=b,
            category="family",
            type_code="parent" if a == p1.id else "child",
            strength=5,
            status="active",
            search_text="family",
        )
        # P2 <-> P3: friend (strength 4, active)
        a2, b2 = (p2.id, p3.id) if p2.id < p3.id else (p3.id, p2.id)
        rel2 = Relationship(
            id=uuid.uuid4(),
            person_a_id=a2,
            person_b_id=b2,
            category="social",
            type_code="friend",
            strength=4,
            status="active",
            search_text="friend",
        )
        db.add_all([rel1, rel2])
        db.commit()

        # Family group with subgroup
        g_root = FamilyGroup(
            id=uuid.uuid4(),
            name="Rahim Clan",
            kind="family",
            root_group_id=uuid.uuid4(),  # will update after id
            anchor_person_id=p1.id,
            search_text="rahim clan",
        )
        g_root.root_group_id = g_root.id
        db.add(g_root)
        db.commit()

        g_sub = FamilyGroup(
            id=uuid.uuid4(),
            name="Tariq Branch",
            kind="family",
            parent_group_id=g_root.id,
            root_group_id=g_root.id,
            anchor_person_id=p2.id,
            search_text="tariq branch",
        )
        db.add(g_sub)
        db.commit()

        gm1 = GroupMember(
            id=uuid.uuid4(),
            group_id=g_root.id,
            person_id=p1.id,
            root_group_id=g_root.id,
            role_label="Head",
        )
        gm2 = GroupMember(
            id=uuid.uuid4(),
            group_id=g_sub.id,
            person_id=p2.id,
            root_group_id=g_root.id,
            role_label="Member",
        )
        db.add_all([gm1, gm2])
        db.commit()

        p1_id = p1.id
        p2_id = p2.id
        p3_id = p3.id
        g_root_id = g_root.id
        g_sub_id = g_sub.id

        return {
            "p1_id": p1_id,
            "p2_id": p2_id,
            "p3_id": p3_id,
            "g_root_id": g_root_id,
            "g_sub_id": g_sub_id,
        }
    finally:
        db.close()


def test_get_ego_graph(seeded_graph, auth_headers):
    p1_id = seeded_graph["p1_id"]
    p2_id = seeded_graph["p2_id"]

    # 1. Depth 1 from P1 should contain P1 and P2
    resp = client.get(f"/api/v1/graph/ego/{p1_id}?depth=1", headers=auth_headers)
    assert resp.status_code == 200
    data = resp.json()
    assert data["center_id"] == str(p1_id)
    assert not data["truncated"]
    node_ids = {n["id"] for n in data["nodes"]}
    assert str(p1_id) in node_ids
    assert str(p2_id) in node_ids

    # 2. Depth 2 from P1 should contain P1, P2, and P3
    p3_id = seeded_graph["p3_id"]
    resp2 = client.get(f"/api/v1/graph/ego/{p1_id}?depth=2", headers=auth_headers)
    assert resp2.status_code == 200
    node_ids2 = {n["id"] for n in resp2.json()["nodes"]}
    assert str(p3_id) in node_ids2

    # 3. Filter category=social should exclude P2 from depth 1 of P1 (only family connected)
    resp3 = client.get(
        f"/api/v1/graph/ego/{p1_id}?depth=1&categories=social", headers=auth_headers
    )
    assert resp3.status_code == 200
    assert len(resp3.json()["nodes"]) == 1  # Only center node P1


def test_expand_person_neighbors(seeded_graph, auth_headers):
    p2_id = seeded_graph["p2_id"]
    p1_id = seeded_graph["p1_id"]
    p3_id = seeded_graph["p3_id"]

    # From P2, exclude P1 -> should return only P3
    resp = client.get(
        f"/api/v1/graph/expand/{p2_id}?exclude={p1_id}", headers=auth_headers
    )
    assert resp.status_code == 200
    data = resp.json()
    assert len(data["nodes"]) == 1
    assert data["nodes"][0]["id"] == str(p3_id)


def test_find_graph_path(seeded_graph, auth_headers):
    p1_id = seeded_graph["p1_id"]
    p3_id = seeded_graph["p3_id"]
    p2_id = seeded_graph["p2_id"]

    # Shortest path from P1 to P3 via P2
    resp = client.get(
        f"/api/v1/graph/path?from_id={p1_id}&to_id={p3_id}&mode=shortest",
        headers=auth_headers,
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["found"] is True
    assert [n["id"] for n in data["path_nodes"]] == [str(p1_id), str(p2_id), str(p3_id)]
    assert len(data["path_edges"]) == 2

    # Strongest path mode
    resp_s = client.get(
        f"/api/v1/graph/path?from_id={p1_id}&to_id={p3_id}&mode=strongest",
        headers=auth_headers,
    )
    assert resp_s.status_code == 200
    data_s = resp_s.json()
    assert data_s["found"] is True
    assert data_s["mode"] == "strongest"


def test_get_family_graph(seeded_graph, auth_headers):
    g_root_id = seeded_graph["g_root_id"]
    p1_id = seeded_graph["p1_id"]
    p2_id = seeded_graph["p2_id"]

    resp = client.get(f"/api/v1/graph/family/{g_root_id}", headers=auth_headers)
    assert resp.status_code == 200
    data = resp.json()
    root = data["root"]
    assert root["id"] == str(g_root_id)
    assert root["name"] == "Rahim Clan"
    assert len(root["members"]) == 1
    assert root["members"][0]["id"] == str(p1_id)
    assert root["members"][0]["role_label"] == "Head"

    # Child branch
    assert len(root["children"]) == 1
    child = root["children"][0]
    assert child["name"] == "Tariq Branch"
    assert len(child["members"]) == 1
    assert child["members"][0]["id"] == str(p2_id)

import uuid
from datetime import UTC, datetime
import pytest
from fastapi.testclient import TestClient

from app.core.db import SessionLocal
from app.core.deps import limiter
from app.core.security import create_access_token
from app.main import app
from app.models.group import FamilyGroup, GroupMember
from app.models.institution import Institution, PersonInstitution
from app.models.note import Note, NoteMention
from app.models.person import Person
from app.models.relationship import Relationship
from app.models.suggestion import SuggestionDismissal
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
        db.query(SuggestionDismissal).delete()
        db.query(NoteMention).delete()
        db.query(Note).delete()
        db.query(GroupMember).delete()
        db.query(FamilyGroup).delete()
        db.query(PersonInstitution).delete()
        db.query(Institution).delete()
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
            username="suggowner",
            password_hash="argon2id$testhash",
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        token = create_access_token(user.id, user.username)
        return {"Authorization": f"Bearer {token}"}
    finally:
        db.close()


def test_profile_auto_suggestions(auth_headers):
    db = SessionLocal()
    try:
        # P1 (Subject), P2 (Candidate with same para_village and same institution)
        p1 = Person(
            id=uuid.uuid4(),
            full_name="Jalal Uddin",
            para_village="Dhanmondi 32",
            is_self=True,
            search_text="jalal uddin",
        )
        p2 = Person(
            id=uuid.uuid4(),
            full_name="Farid Ahmed",
            para_village="Dhanmondi 32",
            is_self=False,
            search_text="farid ahmed",
        )
        db.add_all([p1, p2])
        db.commit()

        # Shared institution
        inst = Institution(
            id=uuid.uuid4(),
            name="Dhaka Medical College",
            type="hospital",
            search_text="dhaka medical college",
        )
        db.add(inst)
        db.commit()

        pi1 = PersonInstitution(
            id=uuid.uuid4(),
            person_id=p1.id,
            institution_id=inst.id,
            is_current=True,
            designation="Consultant",
        )
        pi2 = PersonInstitution(
            id=uuid.uuid4(),
            person_id=p2.id,
            institution_id=inst.id,
            is_current=True,
            designation="Consultant",
        )
        db.add_all([pi1, pi2])
        db.commit()

        p1_id = p1.id
        p2_id = p2.id
    finally:
        db.close()

    resp = client.get(f"/api/v1/suggestions/person/{p1_id}", headers=auth_headers)
    assert resp.status_code == 200
    items = resp.json()
    assert len(items) >= 1
    sugg = items[0]
    assert sugg["candidate"]["id"] == str(p2_id)
    assert sugg["score"] >= 6.0  # same_para (3.0) + current_inst (3.0) + same_desig (1.0)
    codes = {r["code"] for r in sugg["reasons"]}
    assert "same_para_village" in codes
    assert "same_institution_current" in codes


def test_group_member_and_person_groups_suggestions(auth_headers):
    db = SessionLocal()
    try:
        p1 = Person(id=uuid.uuid4(), full_name="Patriarch", is_self=True, search_text="patriarch")
        p2 = Person(id=uuid.uuid4(), full_name="Son Candidate", is_self=False, search_text="son")
        db.add_all([p1, p2])
        db.commit()

        # Family relationship P1 <-> P2 (parent/child)
        a, b = (p1.id, p2.id) if p1.id < p2.id else (p2.id, p1.id)
        rel = Relationship(
            id=uuid.uuid4(),
            person_a_id=a,
            person_b_id=b,
            category="family",
            type_code="parent" if a == p1.id else "child",
            strength=5,
            status="active",
            search_text="family",
        )
        db.add(rel)

        # Group with anchor p1
        grp = FamilyGroup(
            id=uuid.uuid4(),
            name="Khan Dynasty",
            kind="family",
            root_group_id=uuid.uuid4(),
            anchor_person_id=p1.id,
            search_text="khan dynasty",
        )
        grp.root_group_id = grp.id
        db.add(grp)
        db.commit()

        gm = GroupMember(
            id=uuid.uuid4(),
            group_id=grp.id,
            person_id=p1.id,
            root_group_id=grp.id,
            role_label="Head",
        )
        db.add(gm)
        db.commit()

        p1_id, p2_id, grp_id = p1.id, p2.id, grp.id
    finally:
        db.close()

    # 1. Group member suggestions
    resp1 = client.get(f"/api/v1/suggestions/group/{grp_id}", headers=auth_headers)
    assert resp1.status_code == 200
    items1 = resp1.json()
    assert len(items1) >= 1
    assert items1[0]["candidate"]["id"] == str(p2_id)
    # Touching anchor doubles base points (child/parent = 5 * 2 = 10)
    assert items1[0]["score"] >= 10.0

    # 2. Person group suggestions
    resp2 = client.get(f"/api/v1/suggestions/person-groups/{p2_id}", headers=auth_headers)
    assert resp2.status_code == 200
    items2 = resp2.json()
    assert len(items2) >= 1
    assert items2[0]["candidate"]["id"] == str(grp_id)


def test_family_inference_predictions(auth_headers):
    db = SessionLocal()
    try:
        # A (Child) -> B (Parent) -> C (Child, another child of B)
        # Inferred: A and C are siblings!
        pa = Person(id=uuid.uuid4(), full_name="Sibling A", is_self=True, search_text="a")
        pb = Person(id=uuid.uuid4(), full_name="Parent B", is_self=False, search_text="b")
        pc = Person(id=uuid.uuid4(), full_name="Sibling C", is_self=False, search_text="c")
        db.add_all([pa, pb, pc])
        db.commit()

        # A -> B: child -> parent (strength 5)
        # B -> C: parent -> child (strength 5)
        # Stored canonically
        def add_rel(p_x, p_y, code_x_to_y):
            inv = "parent" if code_x_to_y == "child" else "child"
            if p_x.id < p_y.id:
                c = code_x_to_y
            else:
                c = inv
            db.add(
                Relationship(
                    id=uuid.uuid4(),
                    person_a_id=min(p_x.id, p_y.id),
                    person_b_id=max(p_x.id, p_y.id),
                    category="family",
                    type_code=c,
                    strength=5,
                    status="active",
                    search_text="family",
                )
            )

        add_rel(pa, pb, "child")
        add_rel(pb, pc, "parent")
        db.commit()

        pa_id, pc_id = pa.id, pc.id
    finally:
        db.close()

    resp = client.get(f"/api/v1/predictions/family?person_id={pa_id}", headers=auth_headers)
    assert resp.status_code == 200
    items = resp.json()
    assert len(items) >= 1
    pred = items[0]
    assert pred["candidate"]["id"] == str(pc_id)
    assert pred["candidate"]["inferred_role"] == "sibling"
    assert pred["confidence"] >= 0.80


def test_secret_link_predictions(auth_headers):
    db = SessionLocal()
    try:
        # A and C: not directly connected, but share exact household address (>= 8 chars)
        # and age cohort (within 1 year)
        pa = Person(
            id=uuid.uuid4(),
            full_name="Household Member 1",
            address_detail="House 42, Road 11, Banani, Dhaka",
            birth_year=1990,
            search_text="member 1",
        )
        pc = Person(
            id=uuid.uuid4(),
            full_name="Household Member 2",
            address_detail="House 42, Road 11, Banani, Dhaka",
            birth_year=1991,
            search_text="member 2",
        )
        db.add_all([pa, pc])
        db.commit()

        # Co-mention in a note
        note = Note(
            id=uuid.uuid4(),
            person_id=pa.id,
            body="Important discussion with @[Household Member 2]",
            category="general",
            priority="normal",
            rank_ts=datetime.now(UTC),
            search_text="note",
        )
        db.add(note)
        db.commit()

        nm = NoteMention(note_id=note.id, person_id=pc.id)
        db.add(nm)
        db.commit()

        pa_id, pc_id = pa.id, pc.id
    finally:
        db.close()

    resp = client.get(f"/api/v1/predictions/links?person_id={pa_id}", headers=auth_headers)
    assert resp.status_code == 200
    items = resp.json()
    assert len(items) >= 1
    assert items[0]["candidate"]["id"] == str(pc_id)
    assert items[0]["score"] >= 3.0  # household (2.5) + co-mention (1.0)
    codes = {r["code"] for r in items[0]["reasons"]}
    assert "same_household_signal" in codes


def test_dismiss_and_undismiss_flow(auth_headers):
    key = "profile_person:uuid1:uuid2"
    # 1. Dismiss
    d_resp = client.post(
        "/api/v1/suggestions/dismiss",
        json={"kind": "profile_person", "key": key, "payload": {"foo": "bar"}},
        headers=auth_headers,
    )
    assert d_resp.status_code == 200
    d_data = d_resp.json()
    dismissal_id = d_data["id"]
    assert d_data["key"] == key

    # 2. Un-dismiss
    und_resp = client.delete(f"/api/v1/suggestions/dismiss/{dismissal_id}", headers=auth_headers)
    assert und_resp.status_code == 200
    assert und_resp.json()["un_dismissed"] is True

    # 3. 404 on un-dismissing already un-dismissed
    und_resp2 = client.delete(f"/api/v1/suggestions/dismiss/{dismissal_id}", headers=auth_headers)
    assert und_resp2.status_code == 404

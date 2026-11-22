from fastapi.testclient import TestClient

from app.core.db import SessionLocal
from app.main import app
from app.models.group import FamilyGroup
from app.models.institution import Institution
from app.models.location import Location
from app.models.person import Person
from app.models.relation_type import RelationType
from app.seeds.load import load_all_seeds
from app.services.search import get_location_descendant_ids
from app.utils.uuid7 import uuid7

client = TestClient(app)


def setup_module():
    """Ensure seeds are loaded before running location tests."""
    load_all_seeds()


def test_seeded_locations_counts():
    db = SessionLocal()
    try:
        divisions = db.query(Location).filter(Location.level == "division").count()
        districts = db.query(Location).filter(Location.level == "district").count()
        upazilas = db.query(Location).filter(Location.level == "upazila").count()
        relation_types = db.query(RelationType).count()

        assert divisions == 8
        assert districts == 64
        assert upazilas == 495
        assert relation_types == 32
    finally:
        db.close()


def test_location_tree_endpoint_and_etag():
    # 1. First fetch
    res = client.get("/locations")
    assert res.status_code == 200
    data = res.json()
    assert "divisions" in data
    assert len(data["divisions"]) == 8

    # Verify nesting: Dhaka division -> districts -> upazilas
    dhaka_div = next(d for d in data["divisions"] if d["name_en"] == "Dhaka")
    assert len(dhaka_div["districts"]) > 0
    dhaka_dist = next(dst for dst in dhaka_div["districts"] if dst["name_en"] == "Dhaka")
    assert len(dhaka_dist["upazilas"]) > 0

    # 2. Check ETag
    etag = res.headers.get("etag")
    assert etag is not None

    # 3. Conditional request with If-None-Match
    res_cached = client.get("/locations", headers={"If-None-Match": etag})
    assert res_cached.status_code == 304


def test_relation_types_endpoint_and_etag():
    res = client.get("/relation-types")
    assert res.status_code == 200
    items = res.json()
    assert len(items) == 32

    # Check ETag
    etag = res.headers.get("etag")
    assert etag is not None

    res_cached = client.get("/relation-types", headers={"If-None-Match": etag})
    assert res_cached.status_code == 304


def test_search_location_bengali_spelling_tolerance():
    # 1. Exact Bengali
    res1 = client.get("/search/location", params={"q": "ঢাকা"})
    assert res1.status_code == 200
    matched1 = res1.json()["matched_locations"]
    assert len(matched1) > 0
    assert any(m["name_en"] == "Dhaka" for m in matched1)

    # 2. Folded স/শ: 'বরিসাল' -> Barishal
    res2 = client.get("/search/location", params={"q": "বরিসাল"})
    assert res2.status_code == 200
    matched2 = res2.json()["matched_locations"]
    assert len(matched2) > 0
    assert matched2[0]["name_en"] == "Barishal"

    # 3. Folded র/ড়: 'বগুরা' -> Bogura
    res3 = client.get("/search/location", params={"q": "বগুরা"})
    assert res3.status_code == 200
    matched3 = res3.json()["matched_locations"]
    assert len(matched3) > 0
    assert matched3[0]["name_en"] == "Bogura"

    # 4. 'চিটাগাং' -> Chattogram
    res4 = client.get("/search/location", params={"q": "চিটাগাং"})
    assert res4.status_code == 200
    matched4 = res4.json()["matched_locations"]
    assert len(matched4) > 0
    assert matched4[0]["name_en"] == "Chattogram"


def test_search_location_english_misspellings():
    # 1. 'Chittagang' -> Chattogram / Chittagong
    res1 = client.get("/search/location", params={"q": "Chittagang"})
    assert res1.status_code == 200
    matched1 = res1.json()["matched_locations"]
    assert len(matched1) > 0
    assert matched1[0]["name_en"] == "Chattogram"

    # 2. 'Cumila' -> Cumilla / Comilla
    res2 = client.get("/search/location", params={"q": "Cumila"})
    assert res2.status_code == 200
    matched2 = res2.json()["matched_locations"]
    assert len(matched2) > 0
    assert matched2[0]["name_en"] == "Cumilla"

    # 3. 'Jessore' -> Jashore
    res3 = client.get("/search/location", params={"q": "Jessore"})
    assert res3.status_code == 200
    matched3 = res3.json()["matched_locations"]
    assert len(matched3) > 0
    assert matched3[0]["name_en"] == "Jashore"

    # 4. 'Coxsbazar' -> Cox's Bazar
    res4 = client.get("/search/location", params={"q": "Coxsbazar"})
    assert res4.status_code == 200
    matched4 = res4.json()["matched_locations"]
    assert len(matched4) > 0
    assert matched4[0]["name_en"] == "Cox's Bazar"


def test_division_descendant_ids_query():
    db = SessionLocal()
    try:
        # Find Sylhet division ID
        sylhet = (
            db.query(Location)
            .filter(Location.level == "division", Location.name_en == "Sylhet")
            .first()
        )
        assert sylhet is not None

        descendants = get_location_descendant_ids([sylhet.id], db)
        assert sylhet.id in descendants["divisions"]
        # Sylhet division has 4 districts: Sylhet, Moulvibazar, Habiganj, Sunamganj
        assert len(descendants["districts"]) == 4
        # Sylhet division has > 35 upazilas
        assert len(descendants["upazilas"]) >= 35
    finally:
        db.close()


def test_search_location_entities_and_para_village():
    db = SessionLocal()
    try:
        # Find Sylhet division
        sylhet = (
            db.query(Location)
            .filter(Location.level == "division", Location.name_en == "Sylhet")
            .first()
        )
        assert sylhet is not None

        # Create persons and institutions
        p1 = Person(
            id=uuid7(),
            full_name="Sylhet Person",
            division_id=sylhet.id,
            para_village="কাজীপাড়া",
        )
        p2 = Person(
            id=uuid7(),
            full_name="Baghbari Person",
            para_village="বাঘবাড়ি",
        )
        inst1 = Institution(
            id=uuid7(),
            name="Sylhet College",
            type="school",
            division_id=sylhet.id,
            para_village="কাজীপাড়া",
        )
        inst2 = Institution(
            id=uuid7(),
            name="Village NGO",
            type="ngo",
            para_village="বাঘবাড়ি",
        )
        g1_id = uuid7()
        g1 = FamilyGroup(
            id=g1_id,
            name="Sylhet Khan Family",
            kind="family",
            root_group_id=g1_id,
            division_id=sylhet.id,
            para_village="কাজীপাড়া",
        )
        g2_id = uuid7()
        g2 = FamilyGroup(
            id=g2_id,
            name="Baghbari Circle",
            kind="political_circle",
            root_group_id=g2_id,
            para_village="বাঘবাড়ি",
        )
        db.add_all([p1, p2, inst1, inst2, g1, g2])
        db.commit()

        # 1. Search by location query: "Sylhet"
        res = client.get("/search/location", params={"q": "Sylhet"})
        assert res.status_code == 200
        data = res.json()
        assert len(data["matched_locations"]) > 0
        assert data["counts"]["persons"] >= 1
        assert data["counts"]["institutions"] >= 1
        assert data["counts"]["groups"] >= 1
        person_ids = [p["id"] for p in data["persons"]]
        inst_ids = [i["id"] for i in data["institutions"]]
        group_ids = [g["id"] for g in data["groups"]]
        assert str(p1.id) in person_ids
        assert str(inst1.id) in inst_ids
        assert str(g1.id) in group_ids

        # 2. Search by para_village: "কাজীপাড়া"
        res_para = client.get("/search/location", params={"q": "কাজিপাড়া"})
        assert res_para.status_code == 200
        data_para = res_para.json()
        para_person_ids = [p["id"] for p in data_para["persons"]]
        para_inst_ids = [i["id"] for i in data_para["institutions"]]
        para_group_ids = [g["id"] for g in data_para["groups"]]
        assert str(p1.id) in para_person_ids
        assert str(inst1.id) in para_inst_ids
        assert str(g1.id) in para_group_ids

        # 3. Search by unique village: "বাঘবাড়ি"
        res_v = client.get("/search/location", params={"q": "বাঘবাড়ি"})
        assert res_v.status_code == 200
        data_v = res_v.json()
        v_person_ids = [p["id"] for p in data_v["persons"]]
        v_inst_ids = [i["id"] for i in data_v["institutions"]]
        v_group_ids = [g["id"] for g in data_v["groups"]]
        assert str(p2.id) in v_person_ids
        assert str(inst2.id) in v_inst_ids
        assert str(g2.id) in v_group_ids

        # 4. Pagination limit
        res_limit = client.get("/search/location", params={"q": "Sylhet", "limit": 1})
        assert res_limit.status_code == 200
        data_limit = res_limit.json()
        assert len(data_limit["persons"]) <= 1
        assert len(data_limit["institutions"]) <= 1
        assert len(data_limit["groups"]) <= 1

        # Cleanup
        db.delete(p1)
        db.delete(p2)
        db.delete(inst1)
        db.delete(inst2)
        db.delete(g1)
        db.delete(g2)
        db.commit()
    finally:
        db.close()

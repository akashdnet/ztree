import pytest
from fastapi.testclient import TestClient

from app.core.constants import OMNI_WEIGHT_NOTE_CONTENT, OMNI_WEIGHT_PHONE_SUBSTRING
from app.core.db import SessionLocal
from app.core.deps import limiter
from app.main import app
from app.models.location import Location
from app.models.note import Note, NoteMention
from app.models.person import Person
from app.models.relationship import Relationship
from app.services.search import build_omni_snippet, omni_search
from app.utils.bn_text import search_key

client = TestClient(app)


@pytest.fixture(autouse=True)
def clean_db():
    limiter.enabled = False
    db = SessionLocal()
    try:
        db.query(NoteMention).delete()
        db.query(Note).delete()
        db.query(Relationship).delete()
        db.query(Person).delete()
        db.commit()
    finally:
        db.close()


def test_build_omni_snippet_html_escaping_and_marking():
    raw = "He said <script>alert(1)</script> regarding জমি purchase in Dhaka."
    tokens = ["জমি"]
    snippet = build_omni_snippet("note", "source-1", raw, tokens, radius=60)
    assert snippet is not None
    assert snippet.source == "note"
    assert snippet.source_id == "source-1"
    # Ensure raw <script> is escaped
    assert "<script>" not in snippet.text
    assert "&lt;script&gt;" in snippet.text
    # Ensure <mark> wraps matched word
    assert "<mark>জমি</mark>" in snippet.text


def test_build_omni_snippet_phonetic_variant_highlighting():
    # Note has standard 'করিম', user searched with long ee 'করীম'
    raw = "গতকাল করিম সাহেব এসেছিলেন।"
    tokens = ["করীম"]
    snippet = build_omni_snippet("note", "source-2", raw, tokens, radius=60)
    assert snippet is not None
    # Highlights the actual word in text: 'করিম'
    assert "<mark>করিম</mark>" in snippet.text


def test_build_omni_snippet_truncation_with_ellipsis():
    prefix = "A" * 100
    suffix = "B" * 100
    raw = f"{prefix} টার্গেট {suffix}"
    tokens = ["টার্গেট"]
    snippet = build_omni_snippet("note", "source-3", raw, tokens, radius=20)
    assert snippet is not None
    assert snippet.text.startswith("…")
    assert snippet.text.endswith("…")
    assert "<mark>টার্গেট</mark>" in snippet.text


def test_omni_search_empty_and_short_query():
    db = SessionLocal()
    try:
        resp = omni_search("", db)
        assert resp.total == 0
        assert resp.results == []

        resp2 = omni_search("  a  ", db)
        assert resp2.total == 0
        assert resp2.results == []
    finally:
        db.close()


def test_omni_search_endpoint_and_multi_hit():
    db = SessionLocal()
    try:
        # Create test person
        p = Person(
            full_name="তারেক মাহমুদ",
            phones=["01711998877"],
            occupation="ব্যবসায়ী",
            search_text=search_key("তারেক মাহমুদ ব্যবসায়ী"),
        )
        db.add(p)
        db.commit()
        db.refresh(p)
        p_id = p.id

        # Add 2 notes on this person with keyword 'বিনিয়োগ'
        n1 = Note(
            person_id=p.id,
            body="প্রথম বিনিয়োগ প্রস্তাব যাচাই করা হলো।",
            search_text=search_key("প্রথম বিনিয়োগ প্রস্তাব যাচাই করা হলো।"),
            priority="normal",
            category="general",
            rank_ts=p.created_at,
        )
        n2 = Note(
            person_id=p.id,
            body="দ্বিতীয় বিনিয়োগ সম্পন্ন হয়েছে।",
            search_text=search_key("দ্বিতীয় বিনিয়োগ সম্পন্ন হয়েছে।"),
            priority="important",
            category="general",
            rank_ts=p.created_at,
        )
        db.add_all([n1, n2])
        db.commit()
    finally:
        db.close()

    # Search for 'বিনিয়োগ' via API
    res = client.get("/search/omni?q=বিনিয়োগ")
    assert res.status_code == 200
    data = res.json()
    assert data["query"] == "বিনিয়োগ"
    assert data["total"] >= 1

    # Person appears once with deduplicated count
    matching_items = [item for item in data["results"] if item["person"]["id"] == str(p_id)]
    assert len(matching_items) == 1
    item = matching_items[0]
    assert item["total_matches"] == 2
    assert "note" in item["matched_fields"]
    assert item["score"] == pytest.approx(2 * OMNI_WEIGHT_NOTE_CONTENT, rel=1e-2)
    assert len(item["snippets"]) == 2
    assert all(
        "<mark>" in s["text"] and "</mark>" in s["text"] and "বিনি" in s["text"]
        for s in item["snippets"]
    )


def test_omni_search_phone_digits_match():
    db = SessionLocal()
    try:
        p = Person(
            full_name="জাহিদ হাসান",
            phones=["01987654321"],
            search_text=search_key("জাহিদ হাসান"),
        )
        db.add(p)
        db.commit()
        db.refresh(p)
        p_id = p.id
    finally:
        db.close()

    # Search phone substring
    res = client.get("/search/omni?q=87654")
    assert res.status_code == 200
    data = res.json()
    matching = [item for item in data["results"] if item["person"]["id"] == str(p_id)]
    assert len(matching) == 1
    assert "phone" in matching[0]["matched_fields"]
    assert matching[0]["score"] >= OMNI_WEIGHT_PHONE_SUBSTRING


def test_omni_search_relationship_note_matching():
    db = SessionLocal()
    try:
        p1 = Person(
            full_name="শফিক আহমেদ",
            search_text=search_key("শফিক আহমেদ"),
        )
        p2 = Person(
            full_name="রফিক আহমেদ",
            search_text=search_key("রফিক আহমেদ"),
        )
        db.add_all([p1, p2])
        db.commit()
        db.refresh(p1)
        db.refresh(p2)
        p1_id, p2_id = p1.id, p2.id

        # Canonical ordering
        a_id, b_id = (p1_id, p2_id) if p1_id < p2_id else (p2_id, p1_id)
        rel = Relationship(
            person_a_id=a_id,
            person_b_id=b_id,
            category="business",
            type_code="partner",
            strength=4,
            status="active",
            custom_label="জমি সংক্রান্ত অংশীদার",
            note="যৌথ খামার প্রকল্প",
            search_text=search_key("জমি সংক্রান্ত অংশীদার যৌথ খামার প্রকল্প"),
        )
        db.add(rel)
        db.commit()
    finally:
        db.close()

    # Search relationship custom_label
    res = client.get("/search/omni?q=খামার")
    assert res.status_code == 200
    data = res.json()
    res_pids = {item["person"]["id"] for item in data["results"]}
    assert str(p1_id) in res_pids
    assert str(p2_id) in res_pids
    for item in data["results"]:
        if item["person"]["id"] in (str(p1_id), str(p2_id)):
            assert "relationship_note" in item["matched_fields"]
            assert any("<mark>খামার</mark>" in s["text"] for s in item["snippets"])


def test_omni_search_spelling_tolerance_and_english():
    db = SessionLocal()
    try:
        # Person with standard Karim with hrosho-i
        p1 = Person(
            full_name="আব্দুল করিম",
            surname="মন্ডল",
            search_text=search_key("আব্দুল করিম মন্ডল"),
        )
        # Person with English name Shanto
        p2 = Person(
            full_name="Shanto Islam",
            search_text=search_key("Shanto Islam"),
        )
        db.add_all([p1, p2])
        db.commit()
        db.refresh(p1)
        db.refresh(p2)
        p1_id, p2_id = p1.id, p2.id
    finally:
        db.close()

    # Search with long-ee variant 'করীম'
    res1 = client.get("/search/omni?q=করীম")
    assert res1.status_code == 200
    data1 = res1.json()
    assert any(item["person"]["id"] == str(p1_id) for item in data1["results"])

    # Search with lowercase english 'shanto'
    res2 = client.get("/search/omni?q=shanto")
    assert res2.status_code == 200
    data2 = res2.json()
    assert any(item["person"]["id"] == str(p2_id) for item in data2["results"])


def test_omni_search_location_resolution():
    db = SessionLocal()
    try:
        # Fetch a seeded location, e.g. Dhaka or a district
        dhaka = db.query(Location).filter(Location.name_en == "Dhaka").first()
        assert dhaka is not None

        p = Person(
            full_name="কামাল হোসেন",
            division_id=dhaka.id if dhaka.level == "division" else None,
            district_id=dhaka.id if dhaka.level == "district" else None,
            search_text=search_key("কামাল হোসেন"),
        )
        db.add(p)
        db.commit()
        db.refresh(p)
        p_id = p.id
    finally:
        db.close()

    # Search 'Dhaka'
    res = client.get("/search/omni?q=Dhaka")
    assert res.status_code == 200
    data = res.json()
    matching = [item for item in data["results"] if item["person"]["id"] == str(p_id)]
    assert len(matching) == 1
    assert "location" in matching[0]["matched_fields"]


def test_omni_search_and_to_or_fallback():
    db = SessionLocal()
    try:
        p1 = Person(
            full_name="আরিফ খান",
            occupation="ডাক্তার",
            search_text=search_key("আরিফ খান ডাক্তার"),
        )
        p2 = Person(
            full_name="সোহেল খান",
            occupation="প্রকৌশলী",
            search_text=search_key("সোহেল খান প্রকৌশলী"),
        )
        db.add_all([p1, p2])
        db.commit()
        db.refresh(p1)
        db.refresh(p2)
        p1_id, p2_id = p1.id, p2.id
    finally:
        db.close()

    # Query with intersection: "খান ডাক্তার" -> p1 has both "খান" and "ডাক্তার", p2 only has "খান"
    res1 = client.get("/search/omni?q=খান ডাক্তার")
    assert res1.status_code == 200
    data1 = res1.json()
    pids1 = [item["person"]["id"] for item in data1["results"]]
    assert str(p1_id) in pids1
    assert str(p2_id) not in pids1  # intersection excluded p2!

    # Query with disjoint tokens: "ডাক্তার প্রকৌশলী" -> no person has both, falls back to OR
    res2 = client.get("/search/omni?q=ডাক্তার প্রকৌশলী")
    assert res2.status_code == 200
    data2 = res2.json()
    pids2 = [item["person"]["id"] for item in data2["results"]]
    assert str(p1_id) in pids2
    assert str(p2_id) in pids2

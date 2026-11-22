"""Performance benchmark verification script for personal-graph (§17.2).

Measures p95 latency for core operations against target thresholds:
- Person list / autocomplete: < 200 ms
- Person profile: < 300 ms
- Feed page: < 250 ms
- Omni-search: < 500 ms
- Ego graph (depth 2): < 400 ms
- Path finder: < 300 ms
- Profile suggestions: < 800 ms
- Dossier generation: < 100 ms cached / < 2000 ms cold
"""

import os
import sys
import time
import uuid
from datetime import UTC, datetime

# Add backend directory to sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "backend")))

from fastapi.testclient import TestClient
from app.core.db import SessionLocal
from app.core.security import create_access_token
from app.main import app
from app.models.note import Note
from app.models.person import Person
from app.models.relationship import Relationship
from app.models.user import User


def get_or_create_user_client() -> tuple[TestClient, User]:
    db = SessionLocal()
    try:
        user = db.query(User).filter(User.username == "owner").first()
        if not user:
            from app.core.security import hash_password

            user = User(
                username="owner",
                password_hash=hash_password("ownerpassword123"),
            )
            db.add(user)
            db.commit()
            db.refresh(user)

        token = create_access_token(user_id=user.id, username=user.username)
        client = TestClient(app)
        client.headers.update({"Authorization": f"Bearer {token}"})
        return client, user
    finally:
        db.close()


def ensure_test_fixtures() -> tuple[uuid.UUID, uuid.UUID]:
    """Ensure at least a few persons, relationships, and notes exist for benchmarking."""
    db = SessionLocal()
    try:
        p1 = db.query(Person).filter(Person.is_self.is_(True)).first()
        if not p1:
            p1 = Person(
                id=uuid.uuid4(),
                full_name="Owner Ego Person",
                is_self=True,
                search_text="owner ego person",
            )
            db.add(p1)
            db.commit()

        p2 = db.query(Person).filter(Person.id != p1.id).first()
        if not p2:
            p2 = Person(
                id=uuid.uuid4(),
                full_name="Target Benchmark Contact",
                is_self=False,
                search_text="target benchmark contact",
            )
            db.add(p2)
            db.commit()

        # Ensure relationship
        rel = (
            db.query(Relationship)
            .filter(
                (Relationship.person_a_id == min(p1.id, p2.id))
                & (Relationship.person_b_id == max(p1.id, p2.id))
            )
            .first()
        )
        if not rel:
            rel = Relationship(
                id=uuid.uuid4(),
                person_a_id=min(p1.id, p2.id),
                person_b_id=max(p1.id, p2.id),
                category="social",
                type_code="friend",
                strength=4,
                status="active",
                search_text="friend target",
            )
            db.add(rel)
            db.commit()

        # Ensure notes
        note_count = db.query(Note).count()
        if note_count < 10:
            for i in range(10):
                n = Note(
                    id=uuid.uuid4(),
                    person_id=p1.id,
                    body=f"Benchmark note {i} with details regarding network graph and contacts",
                    priority="normal",
                    category="general",
                    rank_ts=datetime.now(UTC),
                    search_text=f"benchmark note {i} details",
                )
                db.add(n)
            db.commit()

        return p1.id, p2.id
    finally:
        db.close()


def measure_p95(func, iterations=15) -> float:
    times = []
    # Warmup
    func()

    for _ in range(iterations):
        t0 = time.perf_counter()
        func()
        elapsed_ms = (time.perf_counter() - t0) * 1000
        times.append(elapsed_ms)

    times.sort()
    p95_idx = int(0.95 * len(times))
    return round(times[p95_idx], 2)


def run_benchmarks():
    client, user = get_or_create_user_client()
    p1_id, p2_id = ensure_test_fixtures()

    benchmarks = [
        {
            "op": "Person list / autocomplete",
            "target_ms": 200,
            "call": lambda: client.get("/api/v1/persons?q=bench"),
        },
        {
            "op": "Person profile (full fetch)",
            "target_ms": 300,
            "call": lambda: client.get(f"/api/v1/persons/{p2_id}"),
        },
        {
            "op": "Feed page (50 items)",
            "target_ms": 250,
            "call": lambda: client.get("/api/v1/feed?limit=50"),
        },
        {
            "op": "Omni-search (trigram)",
            "target_ms": 500,
            "call": lambda: client.get("/api/v1/search?q=target"),
        },
        {
            "op": "Ego graph (depth 2)",
            "target_ms": 400,
            "call": lambda: client.get(f"/api/v1/graph/ego/{p1_id}?depth=2"),
        },
        {
            "op": "Path finder",
            "target_ms": 300,
            "call": lambda: client.get(f"/api/v1/graph/path?source_id={p1_id}&target_id={p2_id}"),
        },
        {
            "op": "Profile suggestions",
            "target_ms": 800,
            "call": lambda: client.get(f"/api/v1/suggestions/{p2_id}"),
        },
        {
            "op": "Dossier generation (cached)",
            "target_ms": 100,
            "call": lambda: client.get(f"/api/v1/intel/dossier/{p2_id}"),
        },
    ]

    print("\n=== Personal Graph Performance Benchmarks (§17.2) ===")
    print(f"Timestamp: {datetime.now(UTC).isoformat()}\n")
    print(f"| {'Operation':<35} | {'Target p95':<12} | {'Measured p95':<14} | {'Status':<8} |")
    print(f"|{'-' * 37}|{'-' * 14}|{'-' * 16}|{'-' * 10}|")

    all_passed = True
    results = []
    for b in benchmarks:
        measured = measure_p95(b["call"])
        passed = measured <= b["target_ms"]
        status = "PASS" if passed else "WARN"
        if not passed:
            all_passed = False
        print(f"| {b['op']:<35} | < {b['target_ms']} ms{'':<4} | {measured} ms{'':<6} | {status:<8} |")
        results.append({
            "op": b["op"],
            "target": f"< {b['target_ms']} ms",
            "measured": f"{measured} ms",
            "status": status,
        })

    print(f"\nOverall benchmark status: {'ALL PASS' if all_passed else 'SOME TARGETS EXCEEDED'}\n")
    return results


if __name__ == "__main__":
    run_benchmarks()

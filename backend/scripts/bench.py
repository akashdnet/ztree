import time

from fastapi.testclient import TestClient

from app.core.db import SessionLocal
from app.core.security import create_access_token
from app.main import app
from app.models.user import User


def run_benchmark():
    db = SessionLocal()
    try:
        user = db.query(User).first()
        if not user:
            user = User(username="bench_owner", password_hash="dummy_hash")
            db.add(user)
            db.commit()
            db.refresh(user)
        token = create_access_token(user_id=user.id, username=user.username)
    finally:
        db.close()

    headers = {"Authorization": f"Bearer {token}"}
    client = TestClient(app)

    # Warmup
    client.get("/persons?limit=50", headers=headers)
    client.get("/persons?q=তানভীর", headers=headers)

    trials = 30
    list_latencies = []
    search_latencies = []

    for _ in range(trials):
        t0 = time.perf_counter()
        res = client.get("/persons?limit=50", headers=headers)
        assert res.status_code == 200
        list_latencies.append((time.perf_counter() - t0) * 1000)

        t0 = time.perf_counter()
        res = client.get("/persons?q=তানভীর", headers=headers)
        assert res.status_code == 200
        search_latencies.append((time.perf_counter() - t0) * 1000)

    list_latencies.sort()
    search_latencies.sort()

    p50_list = list_latencies[int(trials * 0.50)]
    p95_list = list_latencies[int(trials * 0.95)]
    p50_search = search_latencies[int(trials * 0.50)]
    p95_search = search_latencies[int(trials * 0.95)]

    print("==================================================")
    print("         BENCHMARK RESULTS (10,000 Persons)       ")
    print("==================================================")
    print(
        f"Person List (50 items):   p50 = {p50_list:.2f} ms | p95 = {p95_list:.2f} ms (Target < 200ms)"
    )
    print(
        f"Person Autocomplete/Search: p50 = {p50_search:.2f} ms | p95 = {p95_search:.2f} ms (Target < 200ms)"
    )
    print("==================================================")


if __name__ == "__main__":
    run_benchmark()

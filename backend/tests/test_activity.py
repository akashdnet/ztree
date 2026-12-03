import uuid
from fastapi.testclient import TestClient

from app.core.db import SessionLocal
from app.core.deps import limiter
from app.core.security import create_access_token
from app.main import app
from app.models.activity_log import ActivityLog
from app.models.person import Person
from app.models.user import User


def get_auth_headers():
    limiter.enabled = False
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
        return {"Authorization": f"Bearer {token}"}
    finally:
        db.close()


def test_mutations_record_activity_logs_and_queryable():
    """Verify API mutations automatically write chronological entries to activity_logs."""
    headers = get_auth_headers()
    client = TestClient(app)

    # Clear previous activity logs for isolated verification
    db = SessionLocal()
    try:
        db.query(ActivityLog).delete()
        db.commit()
    finally:
        db.close()

    # 1. Create a person -> triggers activity log
    res_create = client.post(
        "/api/v1/persons",
        json={"full_name": "Activity Test Person", "gender": "male"},
        headers=headers,
    )
    assert res_create.status_code == 201
    person_id = res_create.json()["id"]

    # 2. Query /api/v1/activity-logs
    res_logs = client.get("/api/v1/activity-logs?limit=20", headers=headers)
    assert res_logs.status_code == 200
    data = res_logs.json()
    assert data["total"] >= 1
    assert len(data["items"]) >= 1

    latest = data["items"][0]
    assert latest["action"] == "create"
    assert latest["entity_type"] == "person"
    assert latest["summary"] == "Created new person record"
    assert latest["request_id"] is not None
    assert latest["created_at"] is not None

    # 3. Filter by entity_type
    res_filtered = client.get("/api/v1/activity-logs?entity_type=person&action=create", headers=headers)
    assert res_filtered.status_code == 200
    assert res_filtered.json()["total"] >= 1

    # Cleanup created test person
    db = SessionLocal()
    try:
        db.query(Person).filter(Person.id == uuid.UUID(person_id)).delete()
        db.query(ActivityLog).delete()
        db.commit()
    finally:
        db.close()

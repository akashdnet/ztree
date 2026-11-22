import pyotp
import pytest
from fastapi.testclient import TestClient

from app.cli import create_owner, reset_lockout
from app.core.db import SessionLocal
from app.core.deps import limiter
from app.main import app
from app.models.refresh_token import RefreshToken
from app.models.user import User

client = TestClient(app)


@pytest.fixture(autouse=True)
def clean_db():
    """Ensure clean state before each test and disable rate limiter by default."""
    limiter.enabled = False
    db = SessionLocal()
    try:
        db.query(RefreshToken).delete()
        db.query(User).delete()
        db.commit()
    finally:
        db.close()
    yield
    limiter.enabled = True
    db = SessionLocal()
    try:
        db.query(RefreshToken).delete()
        db.query(User).delete()
        db.commit()
    finally:
        db.close()


def test_single_owner_guard():
    # 1. Create first owner
    create_owner("owner1", "StrongPassword123!")

    db = SessionLocal()
    assert db.query(User).count() == 1
    db.close()

    # 2. Attempt to create second owner - must exit with error
    with pytest.raises(SystemExit):
        create_owner("owner2", "AnotherStrongPassword123!")


def test_login_success_and_failure():
    create_owner("akash", "SecurePassword123!")

    # 1. Invalid username
    res = client.post(
        "/auth/login", json={"username": "wronguser", "password": "SecurePassword123!"}
    )
    assert res.status_code == 401
    assert res.json()["error"]["code"] == "invalid_credentials"

    # 2. Invalid password
    res = client.post("/auth/login", json={"username": "akash", "password": "WrongPassword!"})
    assert res.status_code == 401
    assert res.json()["error"]["code"] == "invalid_credentials"

    # 3. Successful login
    res = client.post("/auth/login", json={"username": "akash", "password": "SecurePassword123!"})
    assert res.status_code == 200
    data = res.json()
    assert "access_token" in data
    assert "refresh_token" in data
    assert data["token_type"] == "bearer"


def test_lockout_and_reset():
    create_owner("akash", "SecurePassword123!")

    # Fail 9 times
    for _ in range(9):
        res = client.post("/auth/login", json={"username": "akash", "password": "WrongPassword!"})
        assert res.status_code == 401

    # 10th failure locks account (§3.4)
    res = client.post("/auth/login", json={"username": "akash", "password": "WrongPassword!"})
    assert res.status_code == 403
    assert res.json()["error"]["code"] == "account_locked"

    # Even with correct password, account is locked
    res = client.post("/auth/login", json={"username": "akash", "password": "SecurePassword123!"})
    assert res.status_code == 403

    # Reset lockout via CLI
    reset_lockout("akash")

    # Now login succeeds
    res = client.post("/auth/login", json={"username": "akash", "password": "SecurePassword123!"})
    assert res.status_code == 200


def test_refresh_token_rotation_and_reuse_detection():
    create_owner("akash", "SecurePassword123!")

    # Login to get initial tokens
    login_res = client.post(
        "/auth/login", json={"username": "akash", "password": "SecurePassword123!"}
    )
    assert login_res.status_code == 200
    r1 = login_res.json()["refresh_token"]

    # 1. Refresh rotation (§3.4)
    ref_res1 = client.post("/auth/refresh", json={"refresh_token": r1})
    assert ref_res1.status_code == 200
    r2 = ref_res1.json()["refresh_token"]
    assert r1 != r2

    # 2. Reuse detection: Re-using r1 (which was already rotated)
    reuse_res = client.post("/auth/refresh", json={"refresh_token": r1})
    assert reuse_res.status_code == 401
    assert reuse_res.json()["error"]["code"] == "token_revoked"

    # 3. All tokens were revoked upon reuse detection! So r2 should now also fail:
    ref_res2 = client.post("/auth/refresh", json={"refresh_token": r2})
    assert ref_res2.status_code == 401
    assert ref_res2.json()["error"]["code"] == "token_revoked"


def test_auth_me_and_protected_route():
    create_owner("akash", "SecurePassword123!")

    # No token -> 401
    res = client.get("/auth/me")
    assert res.status_code == 401
    assert res.json()["error"]["code"] == "unauthenticated"

    # Invalid token -> 401
    res = client.get("/auth/me", headers={"Authorization": "Bearer invalid.token.value"})
    assert res.status_code == 401
    assert res.json()["error"]["code"] == "invalid_token"

    # Valid token
    login_res = client.post(
        "/auth/login", json={"username": "akash", "password": "SecurePassword123!"}
    )
    token = login_res.json()["access_token"]

    res = client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 200
    user_data = res.json()
    assert user_data["username"] == "akash"
    assert user_data["totp_enabled"] is False


def test_totp_and_change_password_flow():
    create_owner("akash", "SecurePassword123!")
    login_res = client.post(
        "/auth/login", json={"username": "akash", "password": "SecurePassword123!"}
    )
    token = login_res.json()["access_token"]
    auth_header = {"Authorization": f"Bearer {token}"}

    # 1. Setup 2FA
    setup_res = client.post("/auth/2fa/setup", headers=auth_header)
    assert setup_res.status_code == 200
    secret = setup_res.json()["secret"]

    # Generate valid TOTP code
    totp = pyotp.TOTP(secret)
    valid_code = totp.now()

    # 2. Enable 2FA
    enable_res = client.post("/auth/2fa/enable", json={"code": valid_code}, headers=auth_header)
    assert enable_res.status_code == 200

    # 3. Login now requires TOTP
    res_no_totp = client.post(
        "/auth/login", json={"username": "akash", "password": "SecurePassword123!"}
    )
    assert res_no_totp.status_code == 401
    assert res_no_totp.json()["error"]["code"] == "totp_required"

    # Login with valid TOTP succeeds
    res_totp = client.post(
        "/auth/login",
        json={"username": "akash", "password": "SecurePassword123!", "totp": totp.now()},
    )
    assert res_totp.status_code == 200

    # 4. Change password
    change_res = client.post(
        "/auth/change-password",
        json={"old_password": "SecurePassword123!", "new_password": "NewStrongPassword456!"},
        headers=auth_header,
    )
    assert change_res.status_code == 200

    # Login with new password
    res_new_pwd = client.post(
        "/auth/login",
        json={"username": "akash", "password": "NewStrongPassword456!", "totp": totp.now()},
    )
    assert res_new_pwd.status_code == 200


def test_login_rate_limiting():
    limiter.enabled = True
    create_owner("rate_user", "SecurePassword123!")

    # Exceed 5 per minute rate limit (§3.4)
    for _ in range(5):
        client.post("/auth/login", json={"username": "rate_user", "password": "WrongPassword!"})

    res = client.post("/auth/login", json={"username": "rate_user", "password": "WrongPassword!"})
    assert res.status_code == 429
    assert res.json()["error"]["code"] == "rate_limit_exceeded"
    limiter.enabled = False

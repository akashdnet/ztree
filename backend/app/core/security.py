from datetime import datetime, timedelta, timezone
import hashlib
import secrets
from typing import Any
import uuid
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
import jwt
import pyotp

from app.core.config import get_settings
from app.core.constants import ACCESS_TOKEN_EXPIRE_MINUTES, REFRESH_TOKEN_EXPIRE_DAYS
from app.core.errors import AuthenticationError

settings = get_settings()
ph = PasswordHasher()


def hash_password(password: str) -> str:
    """Hash password using Argon2id with recommended defaults (§3.4)."""
    return ph.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    """Verify password against Argon2id hash."""
    try:
        return ph.verify(password_hash, password)
    except VerifyMismatchError:
        return False
    except Exception:
        return False


def hash_token(raw_token: str) -> str:
    """Hash a token using SHA-256 for secure DB storage (§3.4)."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def generate_refresh_token() -> str:
    """Generate 256-bit URL-safe random string for refresh token."""
    return secrets.token_urlsafe(32)


def create_access_token(user_id: uuid.UUID, username: str) -> str:
    """Create short-lived JWT access token (15 minutes)."""
    now = datetime.now(timezone.utc)
    expires_delta = timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    expire = now + expires_delta

    payload = {
        "sub": str(user_id),
        "username": username,
        "exp": expire,
        "iat": now,
        "type": "access",
    }
    return jwt.encode(payload, settings.JWT_SECRET, algorithm=settings.JWT_ALGORITHM)


def decode_access_token(token: str) -> dict[str, Any]:
    """Decode and validate JWT access token."""
    try:
        payload = jwt.decode(
            token,
            settings.JWT_SECRET,
            algorithms=[settings.JWT_ALGORITHM],
        )
        if payload.get("type") != "access":
            raise AuthenticationError("Invalid token type", code="invalid_token")
        return payload
    except jwt.ExpiredSignatureError:
        raise AuthenticationError("Token has expired", code="token_expired") from None
    except jwt.InvalidTokenError:
        raise AuthenticationError("Invalid authentication token", code="invalid_token") from None


def calculate_refresh_token_expiry() -> datetime:
    """Calculate refresh token expiration datetime (30 days)."""
    return datetime.now(timezone.utc) + timedelta(days=REFRESH_TOKEN_EXPIRE_DAYS)


def generate_totp_secret() -> str:
    """Generate a base32 TOTP secret (§3.4)."""
    return pyotp.random_base32()


def get_totp_uri(secret: str, username: str) -> str:
    """Get provisioning URI for authenticator apps."""
    totp = pyotp.TOTP(secret)
    return totp.provisioning_uri(name=username, issuer_name="Personal Graph")


def verify_totp_code(secret: str, code: str) -> bool:
    """Verify a 6-digit TOTP code against secret with 1-step window."""
    totp = pyotp.TOTP(secret)
    return totp.verify(code.strip(), valid_window=1)

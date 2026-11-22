from collections.abc import Generator
from datetime import datetime, timezone
import uuid
from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from slowapi import Limiter
from slowapi.util import get_remote_address
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.errors import AuthenticationError, ForbiddenError
from app.core.security import decode_access_token
from app.models.user import User

# Rate limiter setup (§3.4, §17.1)
limiter = Limiter(key_func=get_remote_address)

security_scheme = HTTPBearer(auto_error=False)


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(security_scheme),
    db: Session = Depends(get_db),
) -> User:
    """Dependency to retrieve the authenticated user from JWT Bearer token (§3.3)."""
    if not credentials or not credentials.credentials:
        raise AuthenticationError("Authentication required", code="unauthenticated")

    token = credentials.credentials
    payload = decode_access_token(token)

    sub = payload.get("sub")
    if not sub:
        raise AuthenticationError("Invalid token payload", code="invalid_token")

    try:
        user_id = uuid.UUID(sub)
    except ValueError:
        raise AuthenticationError("Invalid user ID in token", code="invalid_token") from None

    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise AuthenticationError("User does not exist", code="user_not_found")

    # Check lockout
    now = datetime.now(timezone.utc)
    if user.locked_until and user.locked_until > now:
        raise ForbiddenError("Account is temporarily locked", code="account_locked")

    return user

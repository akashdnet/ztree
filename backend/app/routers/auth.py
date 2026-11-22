from datetime import datetime, timedelta, timezone
from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.core.constants import (
    LOCKOUT_MINUTES,
    LOGIN_RATE_LIMIT,
    MAX_FAILED_LOGINS,
    PASSWORD_MIN_LENGTH,
)
from app.core.db import get_db
from app.core.deps import get_current_user, limiter
from app.core.errors import (
    AppException,
    AuthenticationError,
    ForbiddenError,
    ValidationError,
)
from app.core.security import (
    calculate_refresh_token_expiry,
    create_access_token,
    generate_refresh_token,
    generate_totp_secret,
    get_totp_uri,
    hash_password,
    hash_token,
    verify_password,
    verify_totp_code,
)
from app.models.refresh_token import RefreshToken
from app.models.user import User
from app.schemas.auth import (
    ChangePasswordRequest,
    LoginRequest,
    LogoutRequest,
    RefreshRequest,
    TokenResponse,
    TotpDisableRequest,
    TotpSetupResponse,
    TotpVerifyRequest,
    UserResponse,
)

router = APIRouter(prefix="/auth", tags=["Auth"])


@router.post("/login", response_model=TokenResponse)
@limiter.limit(LOGIN_RATE_LIMIT)
def login(request: Request, body: LoginRequest, db: Session = Depends(get_db)) -> TokenResponse:
    user = db.query(User).filter(User.username == body.username).first()
    now = datetime.now(timezone.utc)

    if not user:
        raise AuthenticationError("Invalid username or password", code="invalid_credentials")

    # Check lockout
    if user.locked_until and user.locked_until > now:
        raise ForbiddenError(
            f"Account is locked until {user.locked_until.isoformat()}",
            code="account_locked",
            details={"locked_until": user.locked_until.isoformat()},
        )

    # Verify password
    if not verify_password(body.password, user.password_hash):
        user.failed_logins += 1
        if user.failed_logins >= MAX_FAILED_LOGINS:
            user.locked_until = now + timedelta(minutes=LOCKOUT_MINUTES)
            db.commit()
            raise ForbiddenError(
                f"Too many failed login attempts. Locked for {LOCKOUT_MINUTES} minutes.",
                code="account_locked",
            )
        db.commit()
        raise AuthenticationError("Invalid username or password", code="invalid_credentials")

    # Check 2FA
    if user.totp_enabled:
        if not body.totp:
            raise AuthenticationError("2FA code required", code="totp_required")
        if not user.totp_secret or not verify_totp_code(user.totp_secret, body.totp):
            raise AuthenticationError("Invalid 2FA code", code="invalid_totp")

    # Success: reset failed logins
    user.failed_logins = 0
    user.locked_until = None

    access_token = create_access_token(user.id, user.username)
    raw_refresh_token = generate_refresh_token()
    token_record = RefreshToken(
        user_id=user.id,
        token_hash=hash_token(raw_refresh_token),
        expires_at=calculate_refresh_token_expiry(),
        user_agent=request.headers.get("user-agent"),
    )
    db.add(token_record)
    db.commit()

    return TokenResponse(
        access_token=access_token,
        refresh_token=raw_refresh_token,
    )


@router.post("/refresh", response_model=TokenResponse)
def refresh_token(request: Request, body: RefreshRequest, db: Session = Depends(get_db)) -> TokenResponse:
    raw_token = body.refresh_token
    token_hashed = hash_token(raw_token)
    now = datetime.now(timezone.utc)

    token_record = db.query(RefreshToken).filter(RefreshToken.token_hash == token_hashed).first()

    if not token_record:
        raise AuthenticationError("Invalid refresh token", code="invalid_refresh_token")

    # Reuse detection (§3.4)
    if token_record.revoked_at is not None:
        # Revoke all tokens for this user!
        db.query(RefreshToken).filter(RefreshToken.user_id == token_record.user_id).update(
            {"revoked_at": now}
        )
        db.commit()
        raise AuthenticationError("Refresh token has already been used. All sessions revoked.", code="token_revoked")

    if token_record.expires_at < now:
        token_record.revoked_at = now
        db.commit()
        raise AuthenticationError("Refresh token has expired", code="token_expired")

    user = db.query(User).filter(User.id == token_record.user_id).first()
    if not user:
        raise AuthenticationError("User not found", code="user_not_found")

    if user.locked_until and user.locked_until > now:
        raise ForbiddenError("Account is locked", code="account_locked")

    # Rotate refresh token
    new_access_token = create_access_token(user.id, user.username)
    new_raw_refresh = generate_refresh_token()
    new_token_record = RefreshToken(
        user_id=user.id,
        token_hash=hash_token(new_raw_refresh),
        expires_at=calculate_refresh_token_expiry(),
        user_agent=request.headers.get("user-agent"),
    )
    db.add(new_token_record)
    db.flush()

    token_record.revoked_at = now
    token_record.replaced_by = new_token_record.id
    db.commit()

    return TokenResponse(
        access_token=new_access_token,
        refresh_token=new_raw_refresh,
    )


@router.post("/logout")
def logout(body: LogoutRequest, db: Session = Depends(get_db)) -> dict[str, str]:
    if body.refresh_token:
        token_hashed = hash_token(body.refresh_token)
        record = db.query(RefreshToken).filter(RefreshToken.token_hash == token_hashed).first()
        if record:
            record.revoked_at = datetime.now(timezone.utc)
            db.commit()
    return {"status": "logged_out"}


@router.get("/me", response_model=UserResponse)
def get_me(current_user: User = Depends(get_current_user)) -> UserResponse:
    return UserResponse.model_validate(current_user)


@router.post("/change-password")
def change_password(
    body: ChangePasswordRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    if not verify_password(body.old_password, current_user.password_hash):
        raise AuthenticationError("Current password is incorrect", code="invalid_password")

    if len(body.new_password) < PASSWORD_MIN_LENGTH:
        raise ValidationError(
            f"New password must be at least {PASSWORD_MIN_LENGTH} characters",
            code="password_too_short",
        )

    current_user.password_hash = hash_password(body.new_password)
    # Revoke existing refresh tokens
    now = datetime.now(timezone.utc)
    db.query(RefreshToken).filter(RefreshToken.user_id == current_user.id).update(
        {"revoked_at": now}
    )
    db.commit()
    return {"status": "password_changed"}


@router.post("/2fa/setup", response_model=TotpSetupResponse)
def setup_2fa(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TotpSetupResponse:
    secret = generate_totp_secret()
    current_user.totp_secret = secret
    db.commit()

    url = get_totp_uri(secret, current_user.username)
    return TotpSetupResponse(secret=secret, otpauth_url=url)


@router.post("/2fa/enable")
def enable_2fa(
    body: TotpVerifyRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    if not current_user.totp_secret:
        raise AppException(400, "totp_not_setup", "2FA setup has not been initiated")

    if not verify_totp_code(current_user.totp_secret, body.code):
        raise AuthenticationError("Invalid 2FA code", code="invalid_totp")

    current_user.totp_enabled = True
    db.commit()
    return {"status": "2fa_enabled"}


@router.post("/2fa/disable")
def disable_2fa(
    body: TotpDisableRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    if not verify_password(body.password, current_user.password_hash):
        raise AuthenticationError("Password verification failed", code="invalid_password")

    current_user.totp_enabled = False
    current_user.totp_secret = None
    db.commit()
    return {"status": "2fa_disabled"}

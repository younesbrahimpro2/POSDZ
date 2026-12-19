import hashlib
import secrets
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

import jwt
from jwt.exceptions import InvalidTokenError
from pwdlib import PasswordHash

from app.core.config import settings

password_hasher = PasswordHash.recommended()
DUMMY_PASSWORD_HASH = password_hasher.hash("POSDZ-dummy-password-not-for-any-account")


def hash_password(password: str) -> str:
    return password_hasher.hash(password)


def verify_password(password: str, encoded_hash: str | None) -> bool:
    candidate_hash = encoded_hash or DUMMY_PASSWORD_HASH
    valid = password_hasher.verify(password, candidate_hash)
    return valid and encoded_hash is not None


def require_jwt_secret() -> str:
    if settings.jwt_secret is None:
        raise RuntimeError("JWT_SECRET must be configured before authentication is enabled")
    secret = settings.jwt_secret.get_secret_value()
    if len(secret.encode("utf-8")) < 32:
        raise RuntimeError("JWT_SECRET must contain at least 32 bytes")
    return secret


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def new_csrf_token() -> str:
    return secrets.token_urlsafe(32)


def create_token(
    *,
    user_id: UUID,
    organization_id: UUID,
    session_id: UUID,
    token_type: str,
    expires_at: datetime,
    token_id: str | None = None,
) -> str:
    now = datetime.now(UTC)
    payload: dict[str, Any] = {
        "iss": "posdz-api",
        "aud": "posdz-clients",
        "sub": str(user_id),
        "org": str(organization_id),
        "sid": str(session_id),
        "type": token_type,
        "iat": now,
        "nbf": now,
        "exp": expires_at,
    }
    if token_id is not None:
        payload["jti"] = token_id
    return jwt.encode(payload, require_jwt_secret(), algorithm="HS256")


def decode_token(token: str, expected_type: str) -> dict[str, Any] | None:
    try:
        claims = jwt.decode(
            token,
            require_jwt_secret(),
            algorithms=["HS256"],
            issuer="posdz-api",
            audience="posdz-clients",
            options={"require": ["exp", "iat", "nbf", "sub", "org", "sid", "type"]},
        )
    except (InvalidTokenError, RuntimeError, ValueError):
        return None

    if claims.get("type") != expected_type:
        return None

    try:
        UUID(claims["sub"])
        UUID(claims["org"])
        UUID(claims["sid"])
    except (TypeError, ValueError):
        return None
    return claims


def new_refresh_token(
    *,
    user_id: UUID,
    organization_id: UUID,
    session_id: UUID,
    expires_at: datetime,
) -> str:
    return create_token(
        user_id=user_id,
        organization_id=organization_id,
        session_id=session_id,
        token_type="refresh",
        expires_at=expires_at,
        token_id=secrets.token_urlsafe(24),
    )


def new_access_token(
    *,
    user_id: UUID,
    organization_id: UUID,
    session_id: UUID,
) -> str:
    expires_at = datetime.now(UTC) + timedelta(minutes=settings.access_token_minutes)
    return create_token(
        user_id=user_id,
        organization_id=organization_id,
        session_id=session_id,
        token_type="access",
        expires_at=expires_at,
    )

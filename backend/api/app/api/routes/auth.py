import hmac
import json
from datetime import UTC, datetime, timedelta
from typing import Annotated
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import Principal, get_current_principal
from app.core.config import settings
from app.core.database import get_db, set_tenant_context
from app.core.security import (
    decode_token,
    hash_password,
    new_access_token,
    new_csrf_token,
    new_refresh_token,
    require_jwt_secret,
    token_hash,
    verify_password,
)
from app.schemas.auth import (
    AuthResponse,
    AuthUserResponse,
    CurrentUserResponse,
    LoginRequest,
    OrganizationRegistrationRequest,
    OrganizationRegistrationResponse,
)

router = APIRouter(prefix="/auth", tags=["authentication"])

DbSession = Annotated[AsyncSession, Depends(get_db)]
CSRF_COOKIE = "posdz_csrf"
REFRESH_COOKIE = "posdz_refresh"
COOKIE_PATH = "/api/v1/auth"


def _ensure_auth_configured() -> None:
    try:
        require_jwt_secret()
    except RuntimeError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Authentication secrets are not configured",
        ) from exc


def _set_auth_cookies(response: Response, refresh_token: str, csrf_token: str) -> None:
    response.set_cookie(
        key=REFRESH_COOKIE,
        value=refresh_token,
        max_age=settings.refresh_token_days * 24 * 60 * 60,
        httponly=True,
        secure=settings.secure_cookies,
        samesite="strict",
        path=COOKIE_PATH,
    )
    response.set_cookie(
        key=CSRF_COOKIE,
        value=csrf_token,
        max_age=settings.refresh_token_days * 24 * 60 * 60,
        httponly=False,
        secure=settings.secure_cookies,
        samesite="strict",
        path="/",
    )


def _clear_auth_cookies(response: Response) -> None:
    response.delete_cookie(
        key=REFRESH_COOKIE,
        path=COOKIE_PATH,
        secure=settings.secure_cookies,
        httponly=True,
        samesite="strict",
    )
    response.delete_cookie(
        key=CSRF_COOKIE,
        path="/",
        secure=settings.secure_cookies,
        httponly=False,
        samesite="strict",
    )


def _verify_csrf(request: Request) -> None:
    cookie_token = request.cookies.get(CSRF_COOKIE, "")
    header_token = request.headers.get("X-CSRF-Token", "")
    if not cookie_token or not header_token or not hmac.compare_digest(cookie_token, header_token):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="CSRF validation failed",
        )


def _new_token_pair(
    user_id: UUID, organization_id: UUID, session_id: UUID
) -> tuple[str, str, datetime]:
    now = datetime.now(UTC)
    refresh_expires_at = now + timedelta(days=settings.refresh_token_days)
    access_token = new_access_token(
        user_id=user_id,
        organization_id=organization_id,
        session_id=session_id,
    )
    refresh_token = new_refresh_token(
        user_id=user_id,
        organization_id=organization_id,
        session_id=session_id,
        expires_at=refresh_expires_at,
    )
    return access_token, refresh_token, refresh_expires_at


def _auth_response(
    *,
    access_token: str,
    csrf_token: str,
    user_id: UUID,
    email: str,
    full_name: str,
    role: str,
    organization_id: UUID,
    organization_name: str,
) -> AuthResponse:
    return AuthResponse(
        access_token=access_token,
        expires_in=settings.access_token_minutes * 60,
        csrf_token=csrf_token,
        user=AuthUserResponse(
            id=user_id,
            email=email,
            full_name=full_name,
            role=role,
            organization_id=organization_id,
            organization_name=organization_name,
        ),
    )


@router.post(
    "/organizations",
    response_model=OrganizationRegistrationResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create an organisation, its first branch and owner",
)
async def register_organization(payload: OrganizationRegistrationRequest, db: DbSession):
    _ensure_auth_configured()
    organization_id = uuid4()
    branch_id = uuid4()
    owner_user_id = uuid4()

    try:
        async with db.begin():
            await set_tenant_context(db, organization_id, owner_user_id)

            await db.execute(
                text("""
                    INSERT INTO organizations (id, legal_name, trading_name)
                    VALUES (:id, :legal_name, :trading_name)
                """),
                {
                    "id": organization_id,
                    "legal_name": payload.legal_name,
                    "trading_name": payload.trading_name,
                },
            )

            await db.execute(
                text("""
                    INSERT INTO users (id, email, full_name, password_hash)
                    VALUES (:id, :email, :full_name, :password_hash)
                """),
                {
                    "id": owner_user_id,
                    "email": str(payload.email),
                    "full_name": payload.full_name,
                    "password_hash": hash_password(payload.password),
                },
            )

            await db.execute(
                text("""
                    INSERT INTO branches (id, organization_id, code, name)
                    VALUES (:id, :organization_id, :code, :name)
                """),
                {
                    "id": branch_id,
                    "organization_id": organization_id,
                    "code": payload.branch_code.upper(),
                    "name": payload.branch_name,
                },
            )

            await db.execute(
                text("""
                    INSERT INTO memberships (id, organization_id, user_id, role)
                    VALUES (:id, :organization_id, :user_id, 'owner')
                """),
                {
                    "id": uuid4(),
                    "organization_id": organization_id,
                    "user_id": owner_user_id,
                },
            )

            await db.execute(
                text("""
                    INSERT INTO audit_events
                        (organization_id, actor_user_id, action, subject_type, subject_id, metadata)
                    VALUES
                        (:organization_id, :actor_user_id, 'organization.created',
                         'organization', :subject_id, CAST(:metadata AS jsonb))
                """),
                {
                    "organization_id": organization_id,
                    "actor_user_id": owner_user_id,
                    "subject_id": organization_id,
                    "metadata": json.dumps({"branch_id": str(branch_id)}),
                },
            )

            await db.execute(
                text("""
                    INSERT INTO outbox_events
                        (organization_id, aggregate_type, aggregate_id, event_type, payload)
                    VALUES
                        (:organization_id, 'organization', :aggregate_id,
                         'OrganizationCreated', CAST(:payload AS jsonb))
                """),
                {
                    "organization_id": organization_id,
                    "aggregate_id": organization_id,
                    "payload": json.dumps({
                        "organization_id": str(organization_id),
                        "branch_id": str(branch_id),
                    }),
                },
            )
    except IntegrityError as exc:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email or branch code already exists",
        ) from exc

    return OrganizationRegistrationResponse(
        organization_id=organization_id,
        branch_id=branch_id,
        owner_user_id=owner_user_id,
        message="Organisation created. Sign in using its organisation ID.",
    )


@router.post("/login", response_model=AuthResponse, summary="Sign in to an organisation")
async def login(payload: LoginRequest, response: Response, db: DbSession):
    _ensure_auth_configured()

    await set_tenant_context(db, payload.organization_id)
    result = await db.execute(
        text("""
            SELECT id, email, full_name, password_hash, is_active
              FROM users
             WHERE lower(email) = :email
             LIMIT 1
        """),
        {"email": str(payload.email)},
    )
    user = result.mappings().first()

    password_valid = verify_password(
        payload.password,
        user["password_hash"] if user is not None else None,
    )
    if user is None or not password_valid or not user["is_active"]:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email, password or organisation",
        )

    membership_result = await db.execute(
        text("""
            SELECT m.role, o.legal_name AS organization_name
              FROM memberships AS m
              JOIN organizations AS o ON o.id = m.organization_id
             WHERE m.organization_id = :organization_id
               AND m.user_id = :user_id
               AND m.is_active = TRUE
               AND o.id = :organization_id
        """),
        {"organization_id": payload.organization_id, "user_id": user["id"]},
    )
    membership = membership_result.mappings().first()
    if membership is None:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email, password or organisation",
        )

    session_id = uuid4()
    access_token, refresh_token, refresh_expires_at = _new_token_pair(
        user["id"], payload.organization_id, session_id
    )
    csrf_token = new_csrf_token()

    await db.execute(
        text("""
            INSERT INTO user_sessions
                (id, organization_id, user_id, refresh_token_hash, refresh_expires_at)
            VALUES
                (:id, :organization_id, :user_id, :refresh_token_hash, :refresh_expires_at)
        """),
        {
            "id": session_id,
            "organization_id": payload.organization_id,
            "user_id": user["id"],
            "refresh_token_hash": token_hash(refresh_token),
            "refresh_expires_at": refresh_expires_at,
        },
    )
    await db.execute(
        text("""
            INSERT INTO audit_events
                (organization_id, actor_user_id, action, subject_type, subject_id)
            VALUES
                (:organization_id, :actor_user_id, 'auth.session_created',
                 'user_session', :subject_id)
        """),
        {
            "organization_id": payload.organization_id,
            "actor_user_id": user["id"],
            "subject_id": session_id,
        },
    )
    await db.commit()

    _set_auth_cookies(response, refresh_token, csrf_token)
    return _auth_response(
        access_token=access_token,
        csrf_token=csrf_token,
        user_id=user["id"],
        email=user["email"],
        full_name=user["full_name"],
        role=membership["role"],
        organization_id=payload.organization_id,
        organization_name=membership["organization_name"],
    )


@router.post("/refresh", response_model=AuthResponse, summary="Rotate a refresh token")
async def refresh_session(request: Request, response: Response, db: DbSession):
    _ensure_auth_configured()
    _verify_csrf(request)

    refresh_token = request.cookies.get(REFRESH_COOKIE)
    claims = decode_token(refresh_token, "refresh") if refresh_token else None
    if claims is None:
        _clear_auth_cookies(response)
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Session expired")

    user_id = UUID(claims["sub"])
    organization_id = UUID(claims["org"])
    session_id = UUID(claims["sid"])
    await set_tenant_context(db, organization_id, user_id)

    result = await db.execute(
        text("""
            SELECT s.refresh_token_hash, s.refresh_expires_at, s.revoked_at,
                   u.email, u.full_name, u.is_active,
                   m.role, m.is_active AS membership_active,
                   o.legal_name AS organization_name
              FROM user_sessions AS s
              JOIN users AS u ON u.id = s.user_id
              JOIN memberships AS m
                ON m.organization_id = s.organization_id AND m.user_id = s.user_id
              JOIN organizations AS o ON o.id = s.organization_id
             WHERE s.id = :session_id
               AND s.organization_id = :organization_id
               AND s.user_id = :user_id
             FOR UPDATE OF s
        """),
        {
            "session_id": session_id,
            "organization_id": organization_id,
            "user_id": user_id,
        },
    )
    session_row = result.mappings().first()
    if session_row is None:
        await db.rollback()
        _clear_auth_cookies(response)
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Session expired")

    if (
        session_row["revoked_at"] is not None
        or session_row["refresh_expires_at"] <= datetime.now(UTC)
    ):
        await db.rollback()
        _clear_auth_cookies(response)
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Session expired")

    stored_hash = session_row["refresh_token_hash"].strip()
    if not hmac.compare_digest(stored_hash, token_hash(refresh_token)):
        await db.execute(
            text("""
                UPDATE user_sessions
                   SET revoked_at = now(), revoke_reason = 'refresh_token_reuse'
                 WHERE id = :session_id AND organization_id = :organization_id
                   AND revoked_at IS NULL
            """),
            {"session_id": session_id, "organization_id": organization_id},
        )
        await db.commit()
        _clear_auth_cookies(response)
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Session invalidated")

    if not session_row["is_active"] or not session_row["membership_active"]:
        await db.execute(
            text("""
                UPDATE user_sessions
                   SET revoked_at = now(), revoke_reason = 'user_or_membership_disabled'
                 WHERE id = :session_id AND organization_id = :organization_id
            """),
            {"session_id": session_id, "organization_id": organization_id},
        )
        await db.commit()
        _clear_auth_cookies(response)
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Session expired")

    access_token, rotated_refresh_token, refresh_expires_at = _new_token_pair(
        user_id, organization_id, session_id
    )
    csrf_token = new_csrf_token()

    await db.execute(
        text("""
            UPDATE user_sessions
               SET refresh_token_hash = :refresh_token_hash,
                   refresh_expires_at = :refresh_expires_at,
                   last_seen_at = now()
             WHERE id = :session_id AND organization_id = :organization_id
        """),
        {
            "refresh_token_hash": token_hash(rotated_refresh_token),
            "refresh_expires_at": refresh_expires_at,
            "session_id": session_id,
            "organization_id": organization_id,
        },
    )
    await db.commit()

    _set_auth_cookies(response, rotated_refresh_token, csrf_token)
    return _auth_response(
        access_token=access_token,
        csrf_token=csrf_token,
        user_id=user_id,
        email=session_row["email"],
        full_name=session_row["full_name"],
        role=session_row["role"],
        organization_id=organization_id,
        organization_name=session_row["organization_name"],
    )


@router.post(
    "/logout",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Revoke the active refresh session",
)
async def logout(request: Request, response: Response, db: DbSession):
    _verify_csrf(request)
    refresh_token = request.cookies.get(REFRESH_COOKIE)
    claims = decode_token(refresh_token, "refresh") if refresh_token else None

    if claims is not None:
        organization_id = UUID(claims["org"])
        session_id = UUID(claims["sid"])
        user_id = UUID(claims["sub"])
        await set_tenant_context(db, organization_id, user_id)
        await db.execute(
            text("""
                UPDATE user_sessions
                   SET revoked_at = COALESCE(revoked_at, now()),
                       revoke_reason = COALESCE(revoke_reason, 'user_logout')
                 WHERE id = :session_id AND organization_id = :organization_id
                   AND user_id = :user_id
            """),
            {
                "session_id": session_id,
                "organization_id": organization_id,
                "user_id": user_id,
            },
        )
        await db.commit()
    else:
        await db.rollback()

    _clear_auth_cookies(response)
    response.status_code = status.HTTP_204_NO_CONTENT
    return response


@router.get("/me", response_model=CurrentUserResponse, summary="Get the authenticated user")
async def get_me(principal: Annotated[Principal, Depends(get_current_principal)]):
    return CurrentUserResponse(
        id=principal.user_id,
        email=principal.email,
        full_name=principal.full_name,
        role=principal.role,
        organization_id=principal.organization_id,
        organization_name=principal.organization_name,
    )

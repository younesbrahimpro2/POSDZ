from collections.abc import Callable
from dataclasses import dataclass
from typing import Annotated
from uuid import UUID

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db, set_tenant_context
from app.core.security import decode_token

bearer_scheme = HTTPBearer(auto_error=False)

ROLE_PERMISSIONS: dict[str, frozenset[str]] = {
    "owner": frozenset({"*"}),
    "admin": frozenset({"*"}),
    "manager": frozenset({
        "organization:read",
        "catalogue:read", "catalogue:write",
        "inventory:read", "inventory:write",
        "sales:read", "sales:write", "sales:void",
        "cash:read", "cash:write", "cash:register:write",
        "purchases:read", "purchases:write", "purchases:settle",
        "reports:read", "finance:read",
    }),
    "cashier": frozenset({
        "organization:read",
        "catalogue:read", "inventory:read",
        "sales:read", "sales:write",
        "cash:read", "cash:write",
    }),
    "stock_manager": frozenset({
        "organization:read",
        "catalogue:read", "catalogue:write",
        "inventory:read", "inventory:write",
        "purchases:read", "purchases:write",
    }),
    "accountant": frozenset({
        "organization:read",
        "catalogue:read", "sales:read",
        "purchases:read", "purchases:settle", "finance:read", "finance:write",
        "reports:read",
    }),
    "viewer": frozenset({
        "organization:read",
        "catalogue:read", "inventory:read", "sales:read",
        "cash:read", "purchases:read", "finance:read", "reports:read",
    }),
}


@dataclass(frozen=True, slots=True)
class Principal:
    user_id: UUID
    organization_id: UUID
    session_id: UUID
    email: str
    full_name: str
    role: str
    organization_name: str


async def get_current_principal(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> Principal:
    unauthorized = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Authentication required",
        headers={"WWW-Authenticate": "Bearer"},
    )
    if credentials is None:
        raise unauthorized

    claims = decode_token(credentials.credentials, "access")
    if claims is None:
        raise unauthorized

    user_id = UUID(claims["sub"])
    organization_id = UUID(claims["org"])
    session_id = UUID(claims["sid"])

    await set_tenant_context(db, organization_id, user_id)
    result = await db.execute(
        text("""
            SELECT u.id AS user_id, u.email, u.full_name, m.role,
                   o.id AS organization_id, o.legal_name AS organization_name,
                   s.id AS session_id
              FROM user_sessions AS s
              JOIN users AS u ON u.id = s.user_id
              JOIN memberships AS m
                ON m.organization_id = s.organization_id AND m.user_id = s.user_id
              JOIN organizations AS o ON o.id = s.organization_id
             WHERE s.id = :session_id
               AND s.organization_id = :organization_id
               AND s.user_id = :user_id
               AND s.revoked_at IS NULL
               AND s.refresh_expires_at > now()
               AND u.is_active = TRUE
               AND m.is_active = TRUE
        """),
        {
            "session_id": session_id,
            "organization_id": organization_id,
            "user_id": user_id,
        },
    )
    row = result.mappings().first()
    if row is None:
        raise unauthorized

    return Principal(
        user_id=row["user_id"],
        organization_id=row["organization_id"],
        session_id=row["session_id"],
        email=row["email"],
        full_name=row["full_name"],
        role=row["role"],
        organization_name=row["organization_name"],
    )


def require_permission(permission: str) -> Callable:
    async def permission_dependency(
        principal: Annotated[Principal, Depends(get_current_principal)],
    ) -> Principal:
        permissions = ROLE_PERMISSIONS.get(principal.role, frozenset())
        if "*" not in permissions and permission not in permissions:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to perform this action",
            )
        return principal

    return permission_dependency

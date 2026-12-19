from uuid import uuid4

import pytest
from fastapi import HTTPException

from app.api.dependencies import ROLE_PERMISSIONS, Principal, require_permission


def make_principal(role: str) -> Principal:
    return Principal(
        user_id=uuid4(),
        organization_id=uuid4(),
        session_id=uuid4(),
        email="operator@example.test",
        full_name="Test Operator",
        role=role,
        organization_name="Test Organisation",
    )


@pytest.mark.asyncio
async def test_owner_can_access_catalogue_write() -> None:
    principal = make_principal("owner")
    dependency = require_permission("catalogue:write")

    assert await dependency(principal) == principal


@pytest.mark.asyncio
async def test_cashier_cannot_access_finance_write() -> None:
    principal = make_principal("cashier")
    dependency = require_permission("finance:write")

    with pytest.raises(HTTPException) as error:
        await dependency(principal)

    assert error.value.status_code == 403


def test_all_schema_roles_have_explicit_permission_sets() -> None:
    expected = {"owner", "admin", "manager", "cashier", "stock_manager", "accountant", "viewer"}

    assert set(ROLE_PERMISSIONS) == expected

@pytest.mark.asyncio
async def test_cashier_can_operate_sessions_but_cannot_create_registers() -> None:
    principal = make_principal("cashier")
    cash_write = require_permission("cash:write")
    register_write = require_permission("cash:register:write")

    assert await cash_write(principal) == principal
    with pytest.raises(HTTPException) as error:
        await register_write(principal)
    assert error.value.status_code == 403


@pytest.mark.asyncio
async def test_manager_and_accountant_can_settle_supplier_balances() -> None:
    permission = require_permission("purchases:settle")

    manager = make_principal("manager")
    accountant = make_principal("accountant")

    assert await permission(manager) == manager
    assert await permission(accountant) == accountant


@pytest.mark.asyncio
async def test_stock_manager_cannot_settle_supplier_balances() -> None:
    with pytest.raises(HTTPException) as error:
        await require_permission("purchases:settle")(make_principal("stock_manager"))

    assert error.value.status_code == 403


@pytest.mark.asyncio
async def test_stock_manager_can_read_organisation_branches() -> None:
    principal = make_principal("stock_manager")
    dependency = require_permission("organization:read")

    assert await dependency(principal) == principal


@pytest.mark.asyncio
async def test_cashier_can_complete_sale_and_read_receipts() -> None:
    principal = make_principal("cashier")
    sale_write = require_permission("sales:write")
    sale_read = require_permission("sales:read")

    assert await sale_write(principal) == principal
    assert await sale_read(principal) == principal

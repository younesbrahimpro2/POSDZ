from fastapi import APIRouter

from app.api.routes import (
    accounting,
    auth,
    branches,
    cash,
    categories,
    health,
    inventory,
    products,
    purchases,
    sales,
    stock_transfers,
    supplier_payments,
    supplier_returns,
)

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(inventory.router)
api_router.include_router(auth.router)
api_router.include_router(accounting.router)
api_router.include_router(branches.router)
api_router.include_router(categories.router)
api_router.include_router(products.router)
api_router.include_router(purchases.router)
api_router.include_router(supplier_payments.router)
api_router.include_router(stock_transfers.router)
api_router.include_router(supplier_returns.router)
api_router.include_router(sales.router)
api_router.include_router(cash.router)

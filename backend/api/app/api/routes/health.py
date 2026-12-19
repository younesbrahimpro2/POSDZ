from fastapi import APIRouter, HTTPException, status

from app.core.database import check_database_connection

router = APIRouter(prefix="/health", tags=["health"])


@router.get("/live", summary="Process liveness")
async def live() -> dict[str, str]:
    return {"status": "alive"}


@router.get("/ready", summary="Dependency readiness")
async def ready() -> dict[str, str]:
    try:
        connected = await check_database_connection()
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database is unavailable",
        ) from exc

    if not connected:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database is not configured",
        )

    return {"status": "ready"}

import logging

from fastapi import APIRouter, Depends

from app.dependencies import get_store
from app.models.schemas import HealthResponse
from app.store.base import Store

logger = logging.getLogger("clinicalnotesapi")
router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse)
def health_check(store: Store = Depends(get_store)):
    db_ok = store.health_check()
    logger.info("health_check database_ok=%s", db_ok)
    return HealthResponse(
        status="ok" if db_ok else "degraded",
        database="ok" if db_ok else "unavailable",
    )

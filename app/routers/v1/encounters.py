import logging
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status

from app.auth import get_api_key
from app.config import ApiKeyConfig, settings
from app.dependencies import get_store
from app.models.schemas import Encounter, EncounterCreate, PaginatedResponse
from app.store.base import Store
from app.store.exceptions import NotFoundError

logger = logging.getLogger("clinicalnotesapi")
router = APIRouter(prefix="/patients/{patient_id}/encounters", tags=["encounters"])


@router.post("", response_model=Encounter, status_code=status.HTTP_201_CREATED)
def create_encounter(
    patient_id: UUID,
    encounter: EncounterCreate,
    response: Response,
    store: Store = Depends(get_store),
    api_key: ApiKeyConfig = Depends(get_api_key),
):
    try:
        result = store.create_encounter(patient_id, encounter)
    except NotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc

    response.headers["Location"] = (
        f"{settings.api_prefix}/patients/{patient_id}/encounters/{result.id}"
    )
    store.write_audit(api_key.name, "encounter.create", "encounter", str(result.id))
    logger.info("encounter.create encounter_id=%s patient_id=%s", result.id, patient_id)
    return result


@router.get("", response_model=PaginatedResponse[Encounter])
def list_encounters(
    patient_id: UUID,
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    store: Store = Depends(get_store),
    api_key: ApiKeyConfig = Depends(get_api_key),
):
    try:
        items, total = store.list_encounters(patient_id, limit=limit, offset=offset)
    except NotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    return PaginatedResponse(items=items, total=total, limit=limit, offset=offset)


@router.get("/{encounter_id}", response_model=Encounter)
def get_encounter(
    patient_id: UUID,
    encounter_id: UUID,
    store: Store = Depends(get_store),
    api_key: ApiKeyConfig = Depends(get_api_key),
):
    try:
        return store.get_encounter(patient_id, encounter_id)
    except NotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc

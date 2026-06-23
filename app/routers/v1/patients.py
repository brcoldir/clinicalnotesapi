import logging
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status

from app.auth import get_api_key, require_source_system_access
from app.config import ApiKeyConfig, settings
from app.dependencies import get_store
from app.models.schemas import (
    Encounter,
    EncounterCreate,
    PaginatedResponse,
    Patient,
    PatientCreate,
    PatientUpdate,
)
from app.store.base import Store
from app.store.exceptions import NotFoundError

logger = logging.getLogger("clinicalnotesapi")
router = APIRouter(prefix="/patients", tags=["patients"])


@router.post("", response_model=Patient, status_code=status.HTTP_201_CREATED)
def create_patient(
    patient: PatientCreate,
    response: Response,
    store: Store = Depends(get_store),
    api_key: ApiKeyConfig = Depends(get_api_key),
):
    require_source_system_access(patient.source_system, api_key)
    result, created = store.create_or_update_patient(patient)

    response.headers["Location"] = f"{settings.api_prefix}/patients/{result.id}"
    if not created:
        response.status_code = status.HTTP_200_OK

    action = "patient.create" if created else "patient.upsert"
    store.write_audit(api_key.name, action, "patient", str(result.id))
    logger.info("%s patient_id=%s source=%s", action, result.id, patient.source_system)
    return result


@router.get("", response_model=PaginatedResponse[Patient])
def list_patients(
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    store: Store = Depends(get_store),
    api_key: ApiKeyConfig = Depends(get_api_key),
):
    items, total = store.list_patients(limit=limit, offset=offset)
    logger.info("list_patients count=%d", total)
    return PaginatedResponse(items=items, total=total, limit=limit, offset=offset)


@router.get("/{patient_id}", response_model=Patient)
def get_patient(
    patient_id: UUID,
    store: Store = Depends(get_store),
    api_key: ApiKeyConfig = Depends(get_api_key),
):
    patient = store.get_patient(patient_id)
    if patient is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Patient not found")
    return patient


@router.patch("/{patient_id}", response_model=Patient)
def update_patient(
    patient_id: UUID,
    update: PatientUpdate,
    store: Store = Depends(get_store),
    api_key: ApiKeyConfig = Depends(get_api_key),
):
    try:
        patient = store.update_patient(patient_id, update)
    except NotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc

    store.write_audit(api_key.name, "patient.update", "patient", str(patient_id))
    logger.info("patient.update patient_id=%s", patient_id)
    return patient


@router.delete("/{patient_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_patient(
    patient_id: UUID,
    store: Store = Depends(get_store),
    api_key: ApiKeyConfig = Depends(get_api_key),
):
    try:
        store.delete_patient(patient_id)
    except NotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc

    store.write_audit(api_key.name, "patient.delete", "patient", str(patient_id))
    logger.info("patient.delete patient_id=%s", patient_id)
    return None

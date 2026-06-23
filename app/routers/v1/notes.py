import logging
from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status

from app.auth import get_api_key, require_source_system_access
from app.config import ApiKeyConfig, settings
from app.dependencies import get_store
from app.models.schemas import Note, NoteCreate, NoteType, NoteUpdate, PaginatedResponse
from app.store.base import Store
from app.store.exceptions import ConflictError, NotFoundError

logger = logging.getLogger("clinicalnotesapi")
router = APIRouter(prefix="/patients/{patient_id}/notes", tags=["notes"])


@router.post("", response_model=Note, status_code=status.HTTP_201_CREATED)
def create_note(
    patient_id: UUID,
    note: NoteCreate,
    response: Response,
    store: Store = Depends(get_store),
    api_key: ApiKeyConfig = Depends(get_api_key),
):
    require_source_system_access(note.source_system, api_key)
    try:
        result, created = store.create_or_update_note(patient_id, note)
    except NotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except ConflictError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc

    response.headers["Location"] = (
        f"{settings.api_prefix}/patients/{patient_id}/notes/{result.id}"
    )
    if not created:
        response.status_code = status.HTTP_200_OK

    action = "note.create" if created else "note.upsert"
    store.write_audit(api_key.name, action, "note", str(result.id))
    logger.info(
        "%s note_id=%s patient_id=%s source=%s/%s",
        action,
        result.id,
        patient_id,
        note.source_system,
        note.source_note_id,
    )
    return result


@router.get("", response_model=PaginatedResponse[Note])
def list_notes(
    patient_id: UUID,
    note_type: NoteType | None = None,
    encounter_id: UUID | None = None,
    created_after: datetime | None = None,
    created_before: datetime | None = None,
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    store: Store = Depends(get_store),
    api_key: ApiKeyConfig = Depends(get_api_key),
):
    try:
        items, total = store.list_notes(
            patient_id,
            note_type=note_type,
            encounter_id=encounter_id,
            created_after=created_after,
            created_before=created_before,
            limit=limit,
            offset=offset,
        )
    except NotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    return PaginatedResponse(items=items, total=total, limit=limit, offset=offset)


@router.get("/{note_id}", response_model=Note)
def get_note(
    patient_id: UUID,
    note_id: UUID,
    store: Store = Depends(get_store),
    api_key: ApiKeyConfig = Depends(get_api_key),
):
    try:
        return store.get_note(patient_id, note_id)
    except NotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.patch("/{note_id}", response_model=Note)
def update_note(
    patient_id: UUID,
    note_id: UUID,
    update: NoteUpdate,
    store: Store = Depends(get_store),
    api_key: ApiKeyConfig = Depends(get_api_key),
):
    try:
        note = store.update_note(patient_id, note_id, update)
    except NotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc

    store.write_audit(api_key.name, "note.update", "note", str(note_id))
    logger.info("note.update note_id=%s patient_id=%s", note_id, patient_id)
    return note

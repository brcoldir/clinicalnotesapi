import uuid
from datetime import datetime

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.models.db import (
    AuditLogRow,
    EncounterRow,
    NoteRow,
    PatientRow,
    SessionLocal,
    init_db,
)
from app.models.schemas import (
    Address,
    Encounter,
    EncounterCreate,
    Note,
    NoteCreate,
    NoteType,
    NoteUpdate,
    Patient,
    PatientCreate,
    PatientUpdate,
    utc_now,
)
from app.store.base import Store
from app.store.exceptions import ConflictError, NotFoundError


def _patient_from_row(row: PatientRow) -> Patient:
    return Patient(
        id=row.id,
        first_name=row.first_name,
        last_name=row.last_name,
        date_of_birth=row.date_of_birth,
        mrn=row.mrn,
        source_system=row.source_system,
        source_patient_id=row.source_patient_id,
        phone=row.phone,
        address=Address(**row.address),
    )


def _encounter_from_row(row: EncounterRow) -> Encounter:
    return Encounter(id=row.id, patient_id=row.patient_id, encounter_date=row.encounter_date)


def _note_from_row(row: NoteRow) -> Note:
    return Note(
        id=row.id,
        patient_id=row.patient_id,
        encounter_id=row.encounter_id,
        content=row.content,
        created_at=row.created_at,
        updated_at=row.updated_at,
        note_type=NoteType(row.note_type),
        provider_name=row.provider_name,
        provider_npi=row.provider_npi,
        source_system=row.source_system,
        source_note_id=row.source_note_id,
    )


class SqlAlchemyStore(Store):
    def __init__(self) -> None:
        init_db()

    def _session(self) -> Session:
        return SessionLocal()

    def health_check(self) -> bool:
        session = self._session()
        try:
            session.execute(text("SELECT 1"))
            return True
        except Exception:
            return False
        finally:
            session.close()

    def create_or_update_patient(self, patient: PatientCreate) -> tuple[Patient, bool]:
        session = self._session()
        try:
            existing = (
                session.query(PatientRow)
                .filter_by(
                    source_system=patient.source_system,
                    source_patient_id=patient.source_patient_id,
                )
                .one_or_none()
            )
            if existing is not None:
                existing.first_name = patient.first_name
                existing.last_name = patient.last_name
                existing.date_of_birth = patient.date_of_birth
                existing.mrn = patient.mrn
                existing.phone = patient.phone
                existing.address = patient.address.model_dump()
                session.commit()
                session.refresh(existing)
                return _patient_from_row(existing), False

            row = PatientRow(
                id=uuid.uuid4(),
                first_name=patient.first_name,
                last_name=patient.last_name,
                date_of_birth=patient.date_of_birth,
                mrn=patient.mrn,
                source_system=patient.source_system,
                source_patient_id=patient.source_patient_id,
                phone=patient.phone,
                address=patient.address.model_dump(),
            )
            session.add(row)
            session.commit()
            session.refresh(row)
            return _patient_from_row(row), True
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    def list_patients(self, limit: int, offset: int) -> tuple[list[Patient], int]:
        session = self._session()
        try:
            query = session.query(PatientRow)
            total = query.count()
            rows = query.offset(offset).limit(limit).all()
            return [_patient_from_row(r) for r in rows], total
        finally:
            session.close()

    def get_patient(self, patient_id: uuid.UUID) -> Patient | None:
        session = self._session()
        try:
            row = session.get(PatientRow, patient_id)
            return _patient_from_row(row) if row else None
        finally:
            session.close()

    def update_patient(self, patient_id: uuid.UUID, update: PatientUpdate) -> Patient:
        session = self._session()
        try:
            row = session.get(PatientRow, patient_id)
            if row is None:
                raise NotFoundError("Patient not found")
            data = update.model_dump(exclude_unset=True)
            if "address" in data and data["address"] is not None:
                data["address"] = data["address"].model_dump()
            for key, value in data.items():
                setattr(row, key, value)
            session.commit()
            session.refresh(row)
            return _patient_from_row(row)
        except NotFoundError:
            session.rollback()
            raise
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    def delete_patient(self, patient_id: uuid.UUID) -> None:
        session = self._session()
        try:
            row = session.get(PatientRow, patient_id)
            if row is None:
                raise NotFoundError("Patient not found")
            session.delete(row)
            session.commit()
        except NotFoundError:
            session.rollback()
            raise
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    def create_encounter(self, patient_id: uuid.UUID, encounter: EncounterCreate) -> Encounter:
        session = self._session()
        try:
            patient = session.get(PatientRow, patient_id)
            if patient is None:
                raise NotFoundError("Patient not found")
            row = EncounterRow(
                id=uuid.uuid4(),
                patient_id=patient_id,
                encounter_date=encounter.encounter_date,
            )
            session.add(row)
            session.commit()
            session.refresh(row)
            return _encounter_from_row(row)
        except NotFoundError:
            session.rollback()
            raise
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    def list_encounters(
        self, patient_id: uuid.UUID, limit: int, offset: int
    ) -> tuple[list[Encounter], int]:
        session = self._session()
        try:
            if session.get(PatientRow, patient_id) is None:
                raise NotFoundError("Patient not found")
            query = session.query(EncounterRow).filter_by(patient_id=patient_id)
            total = query.count()
            rows = query.offset(offset).limit(limit).all()
            return [_encounter_from_row(r) for r in rows], total
        except NotFoundError:
            raise
        finally:
            session.close()

    def get_encounter(self, patient_id: uuid.UUID, encounter_id: uuid.UUID) -> Encounter:
        session = self._session()
        try:
            if session.get(PatientRow, patient_id) is None:
                raise NotFoundError("Patient not found")
            row = session.get(EncounterRow, encounter_id)
            if row is None or row.patient_id != patient_id:
                raise NotFoundError("Encounter not found")
            return _encounter_from_row(row)
        except NotFoundError:
            raise
        finally:
            session.close()

    def create_or_update_note(self, patient_id: uuid.UUID, note: NoteCreate) -> tuple[Note, bool]:
        session = self._session()
        try:
            if session.get(PatientRow, patient_id) is None:
                raise NotFoundError("Patient not found")

            encounter = session.get(EncounterRow, note.encounter_id)
            if encounter is None or encounter.patient_id != patient_id:
                raise NotFoundError("Encounter not found for this patient")

            existing = (
                session.query(NoteRow)
                .filter_by(source_system=note.source_system, source_note_id=note.source_note_id)
                .one_or_none()
            )
            now = utc_now()

            if existing is not None:
                if existing.patient_id != patient_id:
                    raise ConflictError(
                        "Note resend targets a different patient; cross-patient relocation is not allowed"
                    )
                existing.encounter_id = note.encounter_id
                existing.content = note.content
                existing.note_type = note.note_type.value
                existing.provider_name = note.provider_name
                existing.provider_npi = note.provider_npi
                existing.updated_at = now
                session.commit()
                session.refresh(existing)
                return _note_from_row(existing), False

            row = NoteRow(
                id=uuid.uuid4(),
                patient_id=patient_id,
                encounter_id=note.encounter_id,
                content=note.content,
                created_at=now,
                updated_at=now,
                note_type=note.note_type.value,
                provider_name=note.provider_name,
                provider_npi=note.provider_npi,
                source_system=note.source_system,
                source_note_id=note.source_note_id,
            )
            session.add(row)
            session.commit()
            session.refresh(row)
            return _note_from_row(row), True
        except (NotFoundError, ConflictError):
            session.rollback()
            raise
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    def list_notes(
        self,
        patient_id: uuid.UUID,
        *,
        note_type: NoteType | None = None,
        encounter_id: uuid.UUID | None = None,
        created_after: datetime | None = None,
        created_before: datetime | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[Note], int]:
        session = self._session()
        try:
            if session.get(PatientRow, patient_id) is None:
                raise NotFoundError("Patient not found")

            query = session.query(NoteRow).filter_by(patient_id=patient_id)
            if note_type is not None:
                query = query.filter(NoteRow.note_type == note_type.value)
            if encounter_id is not None:
                query = query.filter(NoteRow.encounter_id == encounter_id)
            if created_after is not None:
                query = query.filter(NoteRow.created_at >= created_after)
            if created_before is not None:
                query = query.filter(NoteRow.created_at <= created_before)

            total = query.count()
            rows = query.offset(offset).limit(limit).all()
            return [_note_from_row(r) for r in rows], total
        except NotFoundError:
            raise
        finally:
            session.close()

    def get_note(self, patient_id: uuid.UUID, note_id: uuid.UUID) -> Note:
        session = self._session()
        try:
            if session.get(PatientRow, patient_id) is None:
                raise NotFoundError("Patient not found")
            row = session.get(NoteRow, note_id)
            if row is None or row.patient_id != patient_id:
                raise NotFoundError("Note not found")
            return _note_from_row(row)
        except NotFoundError:
            raise
        finally:
            session.close()

    def update_note(self, patient_id: uuid.UUID, note_id: uuid.UUID, update: NoteUpdate) -> Note:
        session = self._session()
        try:
            if session.get(PatientRow, patient_id) is None:
                raise NotFoundError("Patient not found")
            row = session.get(NoteRow, note_id)
            if row is None or row.patient_id != patient_id:
                raise NotFoundError("Note not found")

            data = update.model_dump(exclude_unset=True)
            if "note_type" in data and data["note_type"] is not None:
                data["note_type"] = data["note_type"].value
            for key, value in data.items():
                setattr(row, key, value)
            row.updated_at = utc_now()
            session.commit()
            session.refresh(row)
            return _note_from_row(row)
        except NotFoundError:
            session.rollback()
            raise
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    def write_audit(
        self,
        actor: str,
        action: str,
        resource_type: str,
        resource_id: str,
        details: dict | None = None,
    ) -> None:
        session = self._session()
        try:
            session.add(
                AuditLogRow(
                    id=uuid.uuid4(),
                    timestamp=utc_now(),
                    actor=actor,
                    action=action,
                    resource_type=resource_type,
                    resource_id=resource_id,
                    details=details,
                )
            )
            session.commit()
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

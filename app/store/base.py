from abc import ABC, abstractmethod
from datetime import date, datetime
from uuid import UUID

from app.models.schemas import (
    Encounter,
    EncounterCreate,
    Note,
    NoteCreate,
    NoteType,
    NoteUpdate,
    Patient,
    PatientCreate,
    PatientUpdate,
)


class Store(ABC):
    @abstractmethod
    def health_check(self) -> bool:
        pass

    @abstractmethod
    def create_or_update_patient(self, patient: PatientCreate) -> tuple[Patient, bool]:
        """Return (patient, created). created=False means upsert update."""
        pass

    @abstractmethod
    def list_patients(self, limit: int, offset: int) -> tuple[list[Patient], int]:
        pass

    @abstractmethod
    def get_patient(self, patient_id: UUID) -> Patient | None:
        pass

    @abstractmethod
    def update_patient(self, patient_id: UUID, update: PatientUpdate) -> Patient:
        pass

    @abstractmethod
    def delete_patient(self, patient_id: UUID) -> None:
        pass

    @abstractmethod
    def create_encounter(self, patient_id: UUID, encounter: EncounterCreate) -> Encounter:
        pass

    @abstractmethod
    def list_encounters(
        self, patient_id: UUID, limit: int, offset: int
    ) -> tuple[list[Encounter], int]:
        pass

    @abstractmethod
    def get_encounter(self, patient_id: UUID, encounter_id: UUID) -> Encounter:
        pass

    @abstractmethod
    def create_or_update_note(
        self, patient_id: UUID, note: NoteCreate
    ) -> tuple[Note, bool]:
        """Return (note, created). Raises ConflictError on cross-patient resend."""
        pass

    @abstractmethod
    def list_notes(
        self,
        patient_id: UUID,
        *,
        note_type: NoteType | None = None,
        encounter_id: UUID | None = None,
        created_after: datetime | None = None,
        created_before: datetime | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[Note], int]:
        pass

    @abstractmethod
    def get_note(self, patient_id: UUID, note_id: UUID) -> Note:
        pass

    @abstractmethod
    def update_note(self, patient_id: UUID, note_id: UUID, update: NoteUpdate) -> Note:
        pass

    @abstractmethod
    def write_audit(
        self,
        actor: str,
        action: str,
        resource_type: str,
        resource_id: str,
        details: dict | None = None,
    ) -> None:
        pass

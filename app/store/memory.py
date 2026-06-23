from datetime import datetime
from uuid import UUID, uuid4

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
    utc_now,
)
from app.store.base import Store
from app.store.exceptions import ConflictError, NotFoundError


class InMemoryStore(Store):
    def __init__(self) -> None:
        self.patients: dict[UUID, Patient] = {}
        self.encounters: dict[UUID, Encounter] = {}
        self.notes: dict[UUID, list[Note]] = {}
        self.patient_by_source: dict[tuple[str, str], Patient] = {}
        self.note_by_source: dict[tuple[str, str], Note] = {}
        self.audit_logs: list[dict] = []

    def health_check(self) -> bool:
        return True

    def create_or_update_patient(self, patient: PatientCreate) -> tuple[Patient, bool]:
        dedup_key = (patient.source_system, patient.source_patient_id)
        existing = self.patient_by_source.get(dedup_key)
        if existing is not None:
            updated = Patient(id=existing.id, **patient.model_dump())
            self.patients[existing.id] = updated
            self.patient_by_source[dedup_key] = updated
            return updated, False

        new_patient = Patient(id=uuid4(), **patient.model_dump())
        self.patients[new_patient.id] = new_patient
        self.patient_by_source[dedup_key] = new_patient
        self.notes[new_patient.id] = []
        return new_patient, True

    def list_patients(self, limit: int, offset: int) -> tuple[list[Patient], int]:
        all_patients = list(self.patients.values())
        total = len(all_patients)
        return all_patients[offset : offset + limit], total

    def get_patient(self, patient_id: UUID) -> Patient | None:
        return self.patients.get(patient_id)

    def update_patient(self, patient_id: UUID, update: PatientUpdate) -> Patient:
        patient = self.patients.get(patient_id)
        if patient is None:
            raise NotFoundError("Patient not found")
        updated = patient.model_copy(update=update.model_dump(exclude_unset=True))
        self.patients[patient_id] = updated
        self.patient_by_source[(updated.source_system, updated.source_patient_id)] = updated
        return updated

    def delete_patient(self, patient_id: UUID) -> None:
        if patient_id not in self.patients:
            raise NotFoundError("Patient not found")

        patient = self.patients[patient_id]
        del self.patients[patient_id]
        self.patient_by_source.pop((patient.source_system, patient.source_patient_id), None)

        for deleted_note in self.notes.pop(patient_id, []):
            self.note_by_source.pop(
                (deleted_note.source_system, deleted_note.source_note_id), None
            )

        encounter_ids = [
            eid for eid, enc in self.encounters.items() if enc.patient_id == patient_id
        ]
        for encounter_id in encounter_ids:
            del self.encounters[encounter_id]

    def create_encounter(self, patient_id: UUID, encounter: EncounterCreate) -> Encounter:
        if patient_id not in self.patients:
            raise NotFoundError("Patient not found")
        new_encounter = Encounter(id=uuid4(), patient_id=patient_id, **encounter.model_dump())
        self.encounters[new_encounter.id] = new_encounter
        return new_encounter

    def list_encounters(
        self, patient_id: UUID, limit: int, offset: int
    ) -> tuple[list[Encounter], int]:
        if patient_id not in self.patients:
            raise NotFoundError("Patient not found")
        items = [e for e in self.encounters.values() if e.patient_id == patient_id]
        total = len(items)
        return items[offset : offset + limit], total

    def get_encounter(self, patient_id: UUID, encounter_id: UUID) -> Encounter:
        if patient_id not in self.patients:
            raise NotFoundError("Patient not found")
        encounter = self.encounters.get(encounter_id)
        if encounter is None or encounter.patient_id != patient_id:
            raise NotFoundError("Encounter not found")
        return encounter

    def create_or_update_note(self, patient_id: UUID, note: NoteCreate) -> tuple[Note, bool]:
        if patient_id not in self.patients:
            raise NotFoundError("Patient not found")

        encounter = self.encounters.get(note.encounter_id)
        if encounter is None or encounter.patient_id != patient_id:
            raise NotFoundError("Encounter not found for this patient")

        dedup_key = (note.source_system, note.source_note_id)
        existing = self.note_by_source.get(dedup_key)
        now = utc_now()

        if existing is not None:
            if existing.patient_id != patient_id:
                raise ConflictError(
                    "Note resend targets a different patient; cross-patient relocation is not allowed"
                )

            updated_note = existing.model_copy(
                update={
                    **note.model_dump(),
                    "patient_id": patient_id,
                    "updated_at": now,
                }
            )
            self.notes[patient_id][self.notes[patient_id].index(existing)] = updated_note
            self.note_by_source[dedup_key] = updated_note
            return updated_note, False

        new_note = Note(
            id=uuid4(),
            patient_id=patient_id,
            created_at=now,
            updated_at=now,
            **note.model_dump(),
        )
        self.notes[patient_id].append(new_note)
        self.note_by_source[dedup_key] = new_note
        return new_note, True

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
        if patient_id not in self.patients:
            raise NotFoundError("Patient not found")

        items = self.notes.get(patient_id, [])
        if note_type is not None:
            items = [n for n in items if n.note_type == note_type]
        if encounter_id is not None:
            items = [n for n in items if n.encounter_id == encounter_id]
        if created_after is not None:
            items = [n for n in items if n.created_at >= created_after]
        if created_before is not None:
            items = [n for n in items if n.created_at <= created_before]

        total = len(items)
        return items[offset : offset + limit], total

    def get_note(self, patient_id: UUID, note_id: UUID) -> Note:
        if patient_id not in self.patients:
            raise NotFoundError("Patient not found")
        for note in self.notes.get(patient_id, []):
            if note.id == note_id:
                return note
        raise NotFoundError("Note not found")

    def update_note(self, patient_id: UUID, note_id: UUID, update: NoteUpdate) -> Note:
        note = self.get_note(patient_id, note_id)
        updated = note.model_copy(
            update={**update.model_dump(exclude_unset=True), "updated_at": utc_now()}
        )
        self.notes[patient_id][self.notes[patient_id].index(note)] = updated
        self.note_by_source[(updated.source_system, updated.source_note_id)] = updated
        return updated

    def write_audit(
        self,
        actor: str,
        action: str,
        resource_type: str,
        resource_id: str,
        details: dict | None = None,
    ) -> None:
        self.audit_logs.append(
            {
                "actor": actor,
                "action": action,
                "resource_type": resource_type,
                "resource_id": resource_id,
                "details": details,
            }
        )

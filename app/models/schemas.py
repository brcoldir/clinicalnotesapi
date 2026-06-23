from datetime import date, datetime, timezone
from enum import Enum
from typing import Generic, Optional, TypeVar
from uuid import UUID

from pydantic import BaseModel, Field, field_validator


class NoteType(str, Enum):
    SOAP = "SOAP"
    PROGRESS = "progress"
    DISCHARGE = "discharge"


def validate_npi(value: Optional[str]) -> Optional[str]:
    if value is None:
        return None
    digits = value.replace("-", "").strip()
    if len(digits) != 10 or not digits.isdigit():
        raise ValueError("NPI must be exactly 10 digits")
    # Luhn checksum with constant 80840 prefix per CMS spec.
    prefixed = "80840" + digits
    total = 0
    for i, ch in enumerate(reversed(prefixed)):
        n = int(ch)
        if i % 2 == 1:
            n *= 2
            if n > 9:
                n -= 9
        total += n
    if total % 10 != 0:
        raise ValueError("NPI checksum is invalid")
    return digits


def validate_not_future(value: date) -> date:
    if value > date.today():
        raise ValueError("date cannot be in the future")
    return value


class Address(BaseModel):
    street: str
    city: str
    state: str
    zip_code: str


class Patient(BaseModel):
    id: UUID
    first_name: str
    last_name: str
    date_of_birth: date
    mrn: str
    source_system: str
    source_patient_id: str
    phone: str
    address: Address


class PatientCreate(BaseModel):
    first_name: str
    last_name: str
    date_of_birth: date
    mrn: str
    source_system: str
    source_patient_id: str
    phone: str
    address: Address

    @field_validator("date_of_birth")
    @classmethod
    def dob_not_future(cls, value: date) -> date:
        return validate_not_future(value)


class PatientUpdate(BaseModel):
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    date_of_birth: Optional[date] = None
    mrn: Optional[str] = None
    phone: Optional[str] = None
    address: Optional[Address] = None

    @field_validator("date_of_birth")
    @classmethod
    def dob_not_future(cls, value: Optional[date]) -> Optional[date]:
        if value is None:
            return value
        return validate_not_future(value)


class Encounter(BaseModel):
    id: UUID
    patient_id: UUID
    encounter_date: date


class EncounterCreate(BaseModel):
    encounter_date: date


class Note(BaseModel):
    id: UUID
    patient_id: UUID
    encounter_id: UUID
    content: str
    created_at: datetime
    updated_at: datetime
    note_type: NoteType
    provider_name: str
    provider_npi: Optional[str] = None
    source_system: str
    source_note_id: str


class NoteCreate(BaseModel):
    encounter_id: UUID
    content: str
    note_type: NoteType
    provider_name: str
    provider_npi: Optional[str] = None
    source_system: str
    source_note_id: str

    @field_validator("provider_npi")
    @classmethod
    def npi_valid(cls, value: Optional[str]) -> Optional[str]:
        return validate_npi(value)


class NoteUpdate(BaseModel):
    content: Optional[str] = None
    note_type: Optional[NoteType] = None
    provider_name: Optional[str] = None
    provider_npi: Optional[str] = None

    @field_validator("provider_npi")
    @classmethod
    def npi_valid(cls, value: Optional[str]) -> Optional[str]:
        return validate_npi(value)


class HealthResponse(BaseModel):
    status: str
    database: str


T = TypeVar("T")


class PaginatedResponse(BaseModel, Generic[T]):
    items: list[T]
    total: int
    limit: int
    offset: int


def utc_now() -> datetime:
    return datetime.now(timezone.utc)

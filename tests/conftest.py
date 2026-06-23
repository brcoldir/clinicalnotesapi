import os

os.environ["CLINICALNOTESAPI_USE_MEMORY_STORE"] = "true"
os.environ["API_KEYS"] = "test-key:test-integration:*|epic-key:epic-only:Epic"

import pytest
from fastapi.testclient import TestClient

from app.dependencies import get_store
from app.store.memory import InMemoryStore
from main import app

API_HEADERS = {"X-API-Key": "test-integration"}
EPIC_HEADERS = {"X-API-Key": "epic-only"}

client = TestClient(app)


@pytest.fixture(autouse=True)
def fresh_store():
    store = InMemoryStore()
    app.dependency_overrides[get_store] = lambda: store
    yield store
    app.dependency_overrides.clear()


@pytest.fixture
def patient_payload():
    return {
        "first_name": "Jane",
        "last_name": "Doe",
        "date_of_birth": "1985-04-12",
        "mrn": "MRN123",
        "source_system": "Epic",
        "source_patient_id": "EPIC-9988",
        "phone": "555-0100",
        "address": {
            "street": "123 Main St",
            "city": "Springfield",
            "state": "IL",
            "zip_code": "62704",
        },
    }


@pytest.fixture
def encounter_payload():
    return {"encounter_date": "2026-06-20"}


def note_payload(encounter_id, source_note_id="EPIC-NOTE-1"):
    return {
        "encounter_id": encounter_id,
        "content": "Patient presents with...",
        "note_type": "SOAP",
        "provider_name": "Dr. Smith",
        "provider_npi": "1245319599",
        "source_system": "Epic",
        "source_note_id": source_note_id,
    }


def create_patient(payload, headers=API_HEADERS):
    return client.post("/v1/patients", json=payload, headers=headers)


def create_encounter(patient_id, payload, headers=API_HEADERS):
    return client.post(
        f"/v1/patients/{patient_id}/encounters", json=payload, headers=headers
    )

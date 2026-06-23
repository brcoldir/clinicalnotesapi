import pytest

from tests.conftest import (
    API_HEADERS,
    EPIC_HEADERS,
    client,
    create_encounter,
    create_patient,
    note_payload,
)


def test_health_check():
    response = client.get("/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["database"] == "ok"


def test_requires_api_key(patient_payload):
    response = client.post("/v1/patients", json=patient_payload)
    assert response.status_code == 422


def test_create_patient(patient_payload):
    response = create_patient(patient_payload)
    assert response.status_code == 201
    body = response.json()
    assert body["first_name"] == "Jane"
    assert body["last_name"] == "Doe"
    assert body["date_of_birth"] == "1985-04-12"
    assert body["mrn"] == "MRN123"
    assert body["address"]["city"] == "Springfield"
    assert "id" in body
    assert response.headers["Location"].endswith(body["id"])


def test_create_patient_missing_field(patient_payload):
    del patient_payload["mrn"]
    response = create_patient(patient_payload)
    assert response.status_code == 422


def test_create_patient_future_dob(patient_payload):
    patient_payload["date_of_birth"] = "2099-01-01"
    response = create_patient(patient_payload)
    assert response.status_code == 422


def test_create_patient_upsert_on_resend(patient_payload):
    first = create_patient(patient_payload)
    assert first.status_code == 201

    updated_payload = dict(patient_payload, first_name="Janet")
    second = create_patient(updated_payload)
    assert second.status_code == 200
    assert first.json()["id"] == second.json()["id"]
    assert second.json()["first_name"] == "Janet"


def test_list_patients_empty():
    response = client.get("/v1/patients", headers=API_HEADERS)
    assert response.status_code == 200
    body = response.json()
    assert body["items"] == []
    assert body["total"] == 0


def test_list_patients_after_create(patient_payload):
    create_patient(patient_payload)
    response = client.get("/v1/patients", headers=API_HEADERS)
    assert response.status_code == 200
    assert response.json()["total"] == 1


def test_get_patient(patient_payload):
    patient_id = create_patient(patient_payload).json()["id"]
    response = client.get(f"/v1/patients/{patient_id}", headers=API_HEADERS)
    assert response.status_code == 200
    assert response.json()["mrn"] == "MRN123"


def test_get_patient_not_found():
    response = client.get(
        "/v1/patients/00000000-0000-0000-0000-000000000000", headers=API_HEADERS
    )
    assert response.status_code == 404


def test_patch_patient(patient_payload):
    patient_id = create_patient(patient_payload).json()["id"]
    response = client.patch(
        f"/v1/patients/{patient_id}",
        json={"phone": "555-9999"},
        headers=API_HEADERS,
    )
    assert response.status_code == 200
    assert response.json()["phone"] == "555-9999"


def test_delete_patient(patient_payload):
    patient_id = create_patient(patient_payload).json()["id"]
    response = client.delete(f"/v1/patients/{patient_id}", headers=API_HEADERS)
    assert response.status_code == 204

    response = client.get(f"/v1/patients/{patient_id}", headers=API_HEADERS)
    assert response.status_code == 404


def test_delete_patient_not_found():
    response = client.delete(
        "/v1/patients/00000000-0000-0000-0000-000000000000", headers=API_HEADERS
    )
    assert response.status_code == 404


def test_delete_patient_removes_encounters_and_notes(patient_payload, encounter_payload):
    patient_id = create_patient(patient_payload).json()["id"]
    encounter_id = create_encounter(patient_id, encounter_payload).json()["id"]
    client.post(
        f"/v1/patients/{patient_id}/notes",
        json=note_payload(encounter_id),
        headers=API_HEADERS,
    )

    client.delete(f"/v1/patients/{patient_id}", headers=API_HEADERS)

    assert client.get(f"/v1/patients/{patient_id}/notes", headers=API_HEADERS).status_code == 404
    assert (
        client.get(f"/v1/patients/{patient_id}/encounters", headers=API_HEADERS).status_code
        == 404
    )


def test_source_system_authorization(patient_payload):
    cerner_payload = dict(patient_payload, source_system="Cerner", source_patient_id="C-1")
    response = create_patient(cerner_payload, headers=EPIC_HEADERS)
    assert response.status_code == 403


def test_create_encounter(patient_payload, encounter_payload):
    patient_id = create_patient(patient_payload).json()["id"]
    response = create_encounter(patient_id, encounter_payload)
    assert response.status_code == 201
    body = response.json()
    assert body["patient_id"] == patient_id
    assert body["encounter_date"] == "2026-06-20"
    assert "Location" in response.headers


def test_create_encounter_patient_not_found(encounter_payload):
    response = create_encounter("00000000-0000-0000-0000-000000000000", encounter_payload)
    assert response.status_code == 404


def test_create_encounter_future_date(patient_payload):
    patient_id = create_patient(patient_payload).json()["id"]
    response = create_encounter(patient_id, {"encounter_date": "2099-01-01"})
    assert response.status_code == 201
    assert response.json()["encounter_date"] == "2099-01-01"


def test_list_encounters(patient_payload, encounter_payload):
    patient_id = create_patient(patient_payload).json()["id"]
    create_encounter(patient_id, encounter_payload)

    response = client.get(f"/v1/patients/{patient_id}/encounters", headers=API_HEADERS)
    assert response.status_code == 200
    assert response.json()["total"] == 1


def test_get_encounter(patient_payload, encounter_payload):
    patient_id = create_patient(patient_payload).json()["id"]
    encounter_id = create_encounter(patient_id, encounter_payload).json()["id"]

    response = client.get(
        f"/v1/patients/{patient_id}/encounters/{encounter_id}", headers=API_HEADERS
    )
    assert response.status_code == 200
    assert response.json()["id"] == encounter_id


def test_list_encounters_patient_not_found():
    response = client.get(
        "/v1/patients/00000000-0000-0000-0000-000000000000/encounters",
        headers=API_HEADERS,
    )
    assert response.status_code == 404


def test_create_note(patient_payload, encounter_payload):
    patient_id = create_patient(patient_payload).json()["id"]
    encounter_id = create_encounter(patient_id, encounter_payload).json()["id"]

    response = client.post(
        f"/v1/patients/{patient_id}/notes",
        json=note_payload(encounter_id),
        headers=API_HEADERS,
    )
    assert response.status_code == 201
    body = response.json()
    assert body["note_type"] == "SOAP"
    assert body["provider_name"] == "Dr. Smith"
    assert body["provider_npi"] == "1245319599"
    assert body["encounter_id"] == encounter_id
    assert body["patient_id"] == patient_id
    assert body["created_at"] == body["updated_at"]


def test_create_note_invalid_npi(patient_payload, encounter_payload):
    patient_id = create_patient(patient_payload).json()["id"]
    encounter_id = create_encounter(patient_id, encounter_payload).json()["id"]
    payload = note_payload(encounter_id)
    payload["provider_npi"] = "1234567890"

    response = client.post(
        f"/v1/patients/{patient_id}/notes", json=payload, headers=API_HEADERS
    )
    assert response.status_code == 422


def test_create_note_invalid_note_type(patient_payload, encounter_payload):
    patient_id = create_patient(patient_payload).json()["id"]
    encounter_id = create_encounter(patient_id, encounter_payload).json()["id"]
    payload = note_payload(encounter_id)
    payload["note_type"] = "invalid"

    response = client.post(
        f"/v1/patients/{patient_id}/notes", json=payload, headers=API_HEADERS
    )
    assert response.status_code == 422


def test_create_note_optional_npi_omitted(patient_payload, encounter_payload):
    patient_id = create_patient(patient_payload).json()["id"]
    encounter_id = create_encounter(patient_id, encounter_payload).json()["id"]
    payload = note_payload(encounter_id)
    del payload["provider_npi"]

    response = client.post(
        f"/v1/patients/{patient_id}/notes", json=payload, headers=API_HEADERS
    )
    assert response.status_code == 201
    assert response.json()["provider_npi"] is None


def test_create_note_patient_not_found(patient_payload, encounter_payload):
    patient_id = create_patient(patient_payload).json()["id"]
    encounter_id = create_encounter(patient_id, encounter_payload).json()["id"]

    response = client.post(
        "/v1/patients/00000000-0000-0000-0000-000000000000/notes",
        json=note_payload(encounter_id),
        headers=API_HEADERS,
    )
    assert response.status_code == 404


def test_create_note_encounter_not_found(patient_payload):
    patient_id = create_patient(patient_payload).json()["id"]

    response = client.post(
        f"/v1/patients/{patient_id}/notes",
        json=note_payload("00000000-0000-0000-0000-000000000000"),
        headers=API_HEADERS,
    )
    assert response.status_code == 404


def test_create_note_encounter_belongs_to_different_patient(patient_payload, encounter_payload):
    patient_id = create_patient(patient_payload).json()["id"]
    encounter_id = create_encounter(patient_id, encounter_payload).json()["id"]

    other_patient_payload = dict(patient_payload, mrn="MRN999", source_patient_id="EPIC-0000")
    other_patient_id = create_patient(other_patient_payload).json()["id"]

    response = client.post(
        f"/v1/patients/{other_patient_id}/notes",
        json=note_payload(encounter_id),
        headers=API_HEADERS,
    )
    assert response.status_code == 404


def test_resent_note_updates_existing_note_instead_of_duplicating(
    patient_payload, encounter_payload
):
    patient_id = create_patient(patient_payload).json()["id"]
    encounter_id = create_encounter(patient_id, encounter_payload).json()["id"]
    payload = note_payload(encounter_id, source_note_id="EPIC-NOTE-DUPE")

    first_response = client.post(
        f"/v1/patients/{patient_id}/notes", json=payload, headers=API_HEADERS
    )
    updated_payload = dict(payload, content="Updated content after clinician edit")
    second_response = client.post(
        f"/v1/patients/{patient_id}/notes", json=updated_payload, headers=API_HEADERS
    )

    assert first_response.status_code == 201
    assert second_response.status_code == 200
    assert first_response.json()["id"] == second_response.json()["id"]
    assert first_response.json()["created_at"] == second_response.json()["created_at"]
    assert second_response.json()["updated_at"] > first_response.json()["updated_at"]
    assert second_response.json()["content"] == "Updated content after clinician edit"

    notes_response = client.get(f"/v1/patients/{patient_id}/notes", headers=API_HEADERS)
    assert notes_response.json()["total"] == 1


def test_resent_note_with_new_encounter_moves_to_that_encounter(
    patient_payload, encounter_payload
):
    patient_id = create_patient(patient_payload).json()["id"]
    first_encounter_id = create_encounter(patient_id, encounter_payload).json()["id"]
    second_encounter_id = create_encounter(
        patient_id, {"encounter_date": "2026-07-01"}
    ).json()["id"]

    payload = note_payload(first_encounter_id, source_note_id="EPIC-NOTE-MOVE")
    client.post(f"/v1/patients/{patient_id}/notes", json=payload, headers=API_HEADERS)

    moved_payload = dict(payload, encounter_id=second_encounter_id)
    response = client.post(
        f"/v1/patients/{patient_id}/notes", json=moved_payload, headers=API_HEADERS
    )

    assert response.status_code == 200
    assert response.json()["encounter_id"] == second_encounter_id

    notes_response = client.get(f"/v1/patients/{patient_id}/notes", headers=API_HEADERS)
    assert notes_response.json()["total"] == 1
    assert notes_response.json()["items"][0]["encounter_id"] == second_encounter_id


def test_resent_note_with_encounter_on_different_patient_returns_409(
    patient_payload, encounter_payload
):
    patient_id = create_patient(patient_payload).json()["id"]
    encounter_id = create_encounter(patient_id, encounter_payload).json()["id"]
    payload = note_payload(encounter_id, source_note_id="EPIC-NOTE-CROSS-PATIENT")
    client.post(f"/v1/patients/{patient_id}/notes", json=payload, headers=API_HEADERS)

    other_patient_payload = dict(patient_payload, mrn="MRN999", source_patient_id="EPIC-0000")
    other_patient_id = create_patient(other_patient_payload).json()["id"]
    other_encounter_id = create_encounter(other_patient_id, encounter_payload).json()["id"]

    moved_payload = dict(payload, encounter_id=other_encounter_id)
    response = client.post(
        f"/v1/patients/{other_patient_id}/notes", json=moved_payload, headers=API_HEADERS
    )

    assert response.status_code == 409

    original_patient_notes = client.get(
        f"/v1/patients/{patient_id}/notes", headers=API_HEADERS
    ).json()
    other_patient_notes = client.get(
        f"/v1/patients/{other_patient_id}/notes", headers=API_HEADERS
    ).json()
    assert original_patient_notes["total"] == 1
    assert other_patient_notes["total"] == 0


def test_same_source_note_id_different_source_system_is_not_a_duplicate(
    patient_payload, encounter_payload
):
    patient_id = create_patient(patient_payload).json()["id"]
    encounter_id = create_encounter(patient_id, encounter_payload).json()["id"]

    epic_payload = note_payload(encounter_id, source_note_id="NOTE-1")
    cerner_payload = dict(note_payload(encounter_id, source_note_id="NOTE-1"), source_system="Cerner")

    client.post(f"/v1/patients/{patient_id}/notes", json=epic_payload, headers=API_HEADERS)
    client.post(f"/v1/patients/{patient_id}/notes", json=cerner_payload, headers=API_HEADERS)

    response = client.get(f"/v1/patients/{patient_id}/notes", headers=API_HEADERS)
    assert response.json()["total"] == 2


def test_list_notes_filter_by_type(patient_payload, encounter_payload):
    patient_id = create_patient(patient_payload).json()["id"]
    encounter_id = create_encounter(patient_id, encounter_payload).json()["id"]
    client.post(
        f"/v1/patients/{patient_id}/notes",
        json=note_payload(encounter_id, source_note_id="N1"),
        headers=API_HEADERS,
    )
    discharge_payload = dict(note_payload(encounter_id, source_note_id="N2"), note_type="discharge")
    client.post(
        f"/v1/patients/{patient_id}/notes", json=discharge_payload, headers=API_HEADERS
    )

    response = client.get(
        f"/v1/patients/{patient_id}/notes",
        params={"note_type": "discharge"},
        headers=API_HEADERS,
    )
    assert response.json()["total"] == 1
    assert response.json()["items"][0]["note_type"] == "discharge"


def test_get_note(patient_payload, encounter_payload):
    patient_id = create_patient(patient_payload).json()["id"]
    encounter_id = create_encounter(patient_id, encounter_payload).json()["id"]
    note_id = client.post(
        f"/v1/patients/{patient_id}/notes",
        json=note_payload(encounter_id),
        headers=API_HEADERS,
    ).json()["id"]

    response = client.get(
        f"/v1/patients/{patient_id}/notes/{note_id}", headers=API_HEADERS
    )
    assert response.status_code == 200
    assert response.json()["id"] == note_id


def test_patch_note(patient_payload, encounter_payload):
    patient_id = create_patient(patient_payload).json()["id"]
    encounter_id = create_encounter(patient_id, encounter_payload).json()["id"]
    note_id = client.post(
        f"/v1/patients/{patient_id}/notes",
        json=note_payload(encounter_id),
        headers=API_HEADERS,
    ).json()["id"]

    response = client.patch(
        f"/v1/patients/{patient_id}/notes/{note_id}",
        json={"content": "Patched content"},
        headers=API_HEADERS,
    )
    assert response.status_code == 200
    assert response.json()["content"] == "Patched content"


def test_audit_log_on_create(fresh_store, patient_payload):
    create_patient(patient_payload)
    assert len(fresh_store.audit_logs) >= 1
    assert fresh_store.audit_logs[0]["action"] == "patient.create"


def test_request_id_header():
    response = client.get("/health", headers={"X-Request-ID": "test-req-1"})
    assert response.headers["X-Request-ID"] == "test-req-1"

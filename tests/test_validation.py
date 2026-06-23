import pytest

from app.models.schemas import validate_npi, validate_not_future
from datetime import date


def test_validate_npi_accepts_valid_npi():
    assert validate_npi("1245319599") == "1245319599"


def test_validate_npi_rejects_invalid_checksum():
    with pytest.raises(ValueError, match="checksum"):
        validate_npi("1234567890")


def test_validate_npi_rejects_wrong_length():
    with pytest.raises(ValueError, match="10 digits"):
        validate_npi("123")


def test_validate_not_future_rejects_future_date():
    with pytest.raises(ValueError, match="future"):
        validate_not_future(date(2099, 1, 1))

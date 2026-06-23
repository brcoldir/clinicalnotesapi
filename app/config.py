import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

# Load .env from the project root (one level above app/).
load_dotenv(Path(__file__).resolve().parent.parent / ".env")


@dataclass(frozen=True)
class ApiKeyConfig:
    key: str
    name: str
    allowed_source_systems: frozenset[str] | None  # None = all systems


def _parse_api_keys(raw: str) -> dict[str, ApiKeyConfig]:
    """Parse API_KEYS env var.

    Format: ``name:key:Epic,Cerner`` or ``name:key:*`` for unrestricted access.
    Multiple keys separated by ``|``.
    """
    keys: dict[str, ApiKeyConfig] = {}
    if not raw.strip():
        return keys

    for entry in raw.split("|"):
        parts = entry.strip().split(":")
        if len(parts) < 3:
            continue
        name, key, systems_raw = parts[0], parts[1], parts[2]
        if systems_raw == "*":
            allowed: frozenset[str] | None = None
        else:
            allowed = frozenset(s.strip() for s in systems_raw.split(",") if s.strip())
        keys[key] = ApiKeyConfig(key=key, name=name, allowed_source_systems=allowed)
    return keys


class Settings:
    def __init__(self) -> None:
        self.database_url: str = os.getenv("DATABASE_URL", "sqlite:///./clinicalnotesapi.db")
        self.api_keys: dict[str, ApiKeyConfig] = _parse_api_keys(os.getenv("API_KEYS", ""))
        cors_raw = os.getenv("CORS_ORIGINS", "")
        self.cors_origins: list[str] = (
            [o.strip() for o in cors_raw.split(",") if o.strip()]
            if cors_raw
            else ["*"]
        )
        self.log_json: bool = os.getenv("LOG_JSON", "false").lower() == "true"
        self.api_prefix: str = "/v1"

    def require_api_keys_in_production(self) -> None:
        if self.database_url.startswith("postgresql") and not self.api_keys:
            raise RuntimeError("API_KEYS must be set in .env when using PostgreSQL")


settings = Settings()

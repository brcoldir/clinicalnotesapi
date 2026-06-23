from fastapi import Header, HTTPException, status

from app.config import ApiKeyConfig, settings


def get_api_key(x_api_key: str = Header(..., alias="X-API-Key")) -> ApiKeyConfig:
    key_config = settings.api_keys.get(x_api_key)
    if key_config is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing API key",
        )
    return key_config


def require_source_system_access(source_system: str, api_key: ApiKeyConfig) -> None:
    if api_key.allowed_source_systems is None:
        return
    if source_system not in api_key.allowed_source_systems:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"API key is not authorized for source system '{source_system}'",
        )

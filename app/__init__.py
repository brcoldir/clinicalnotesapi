from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.dependencies import get_store
from app.logging_config import configure_logging
from app.middleware import RequestIdMiddleware
from app.routers.v1 import encounters, health, notes, patients


def create_app() -> FastAPI:
    configure_logging(settings.log_json)
    settings.require_api_keys_in_production()

    @asynccontextmanager
    async def lifespan(application: FastAPI):
        get_store().health_check()
        yield

    application = FastAPI(
        title="Clinical Notes API",
        version="1.0.0",
        lifespan=lifespan,
    )

    application.add_middleware(RequestIdMiddleware)
    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    application.include_router(health.router)
    application.include_router(patients.router, prefix=settings.api_prefix)
    application.include_router(encounters.router, prefix=settings.api_prefix)
    application.include_router(notes.router, prefix=settings.api_prefix)

    return application


app = create_app()

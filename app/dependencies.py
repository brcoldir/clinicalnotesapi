import os

from app.config import settings
from app.store.base import Store
from app.store.memory import InMemoryStore
from app.store.sqlalchemy_store import SqlAlchemyStore

_store: Store | None = None


def get_store() -> Store:
    global _store
    if _store is None:
        if os.getenv("CLINICALNOTESAPI_USE_MEMORY_STORE", "").lower() == "true":
            _store = InMemoryStore()
        else:
            _store = SqlAlchemyStore()
    return _store


def set_store(store: Store) -> None:
    global _store
    _store = store


def reset_store() -> None:
    global _store
    _store = None

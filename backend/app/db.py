"""Database engine and session helpers."""
import os
from collections.abc import Generator
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

_engine = None
_session_factory = None

def get_database_url() -> str | None:
    return os.getenv("DATABASE_URL")

def get_engine():
    global _engine, _session_factory
    url = get_database_url()
    if not url:
        return None
    if _engine is None:
        _engine = create_engine(url, pool_pre_ping=True)
        _session_factory = sessionmaker(bind=_engine, autoflush=False, expire_on_commit=False)
    return _engine

def get_session_factory():
    get_engine()
    return _session_factory

def get_session() -> Generator[Session, None, None]:
    factory = get_session_factory()
    if factory is None:
        raise RuntimeError("DATABASE_URL is not configured")
    session = factory()
    try:
        yield session
    finally:
        session.close()

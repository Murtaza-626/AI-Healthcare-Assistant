"""
database.py
SQLAlchemy connection and session lifecycle management.

The engine is created on first use rather than on import, so this module can be
imported without a configured database (needed by the test suite of Section 7.2).
"""
from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

from config import get_settings

# Base class for the declarative ORM models in models.py
Base = declarative_base()

_engine = None
_SessionLocal = None


def _normalise_url(url: str) -> str:
    """Pin the PostgreSQL driver explicitly.

    SQLAlchemy 2.1 resolves a bare 'postgresql://' URL to psycopg (v3), while
    this project installs psycopg2-binary, so a bare URL raises
    ModuleNotFoundError: No module named 'psycopg'. Naming the driver keeps the
    same .env working across SQLAlchemy versions.
    """
    if url.startswith("postgresql://"):
        return url.replace("postgresql://", "postgresql+psycopg2://", 1)
    return url


def get_engine():
    """Return the shared engine, creating it on first use.

    pool_pre_ping checks connection health before a query is issued, which
    avoids stale-connection errors after the database restarts.
    """
    global _engine
    if _engine is None:
        _engine = create_engine(_normalise_url(get_settings().DATABASE_URL), pool_pre_ping=True)
    return _engine


def get_session_factory():
    """Return the shared session factory, creating it on first use."""
    global _SessionLocal
    if _SessionLocal is None:
        _SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=get_engine())
    return _SessionLocal


def get_db():
    """FastAPI dependency yielding one database session per request."""
    db = get_session_factory()()
    try:
        yield db
    finally:
        db.close()

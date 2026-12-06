from collections.abc import Iterator
from contextlib import contextmanager

from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import settings


def normalize_database_url(url: str) -> str:
    """Ensure SQLAlchemy uses psycopg 3 driver rather than legacy psycopg2."""
    if url.startswith("postgresql://"):
        return url.replace("postgresql://", "postgresql+psycopg://", 1)
    if url.startswith("postgres://"):
        return url.replace("postgres://", "postgresql+psycopg://", 1)
    return url


class Base(DeclarativeBase):
    """Base declarative class for all ORM models."""


_engine: Engine = create_engine(
    normalize_database_url(settings.DATABASE_URL),
    pool_pre_ping=True,
    future=True,
)
_SessionLocal: sessionmaker[Session] = sessionmaker(
    bind=_engine,
    autoflush=False,
    expire_on_commit=False,
)


def get_engine() -> Engine:
    """Return the active SQLAlchemy engine."""
    return _engine


def get_session_factory() -> sessionmaker[Session]:
    """Return the active sessionmaker."""
    return _SessionLocal


def configure_database(database_url: str) -> Engine:
    """Reconfigure the global engine and session factory (primarily for tests)."""
    global _engine, _SessionLocal
    _engine.dispose()
    _engine = create_engine(
        normalize_database_url(database_url),
        pool_pre_ping=True,
        future=True,
    )
    _SessionLocal = sessionmaker(
        bind=_engine,
        autoflush=False,
        expire_on_commit=False,
    )
    return _engine


@contextmanager
def unit_of_work(session: Session | None = None) -> Iterator[Session]:
    """Manage a single database transaction per service call.

    If an existing session is supplied, callers manage its lifecycle.
    """
    if session is not None:
        yield session
        return

    db = _SessionLocal()
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()

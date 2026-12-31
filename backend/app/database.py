"""
Database engine and session setup using SQLAlchemy 2.0.

Works with SQLite locally and PostgreSQL in production simply by changing
DATABASE_URL in .env.
"""

from collections.abc import Generator
from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import get_settings


class Base(DeclarativeBase):
    """Base class that all SQLAlchemy ORM models inherit from."""


def _build_engine():
    settings = get_settings()
    url = settings.database_url

    # SQLite needs check_same_thread=False because FastAPI handles requests
    # across worker threads. PostgreSQL does not accept this argument.
    connect_args = {"check_same_thread": False} if url.startswith("sqlite") else {}

    engine = create_engine(url, connect_args=connect_args, pool_pre_ping=True)

    # SQLite disables foreign-key enforcement by default; turn it on explicitly
    # so cascading rules and referential integrity behave like PostgreSQL.
    if url.startswith("sqlite"):
        @event.listens_for(engine, "connect")
        def _enable_sqlite_fk(dbapi_connection, _connection_record):
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

    return engine


engine = _build_engine()
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def get_db() -> Generator[Session, None, None]:
    """
    FastAPI dependency that yields one database session per request
    and always closes it cleanly afterwards.
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    """Create all tables defined in models.py if they do not exist yet."""
    # Import models so SQLAlchemy registers them on Base.metadata before create_all
    from app import models  # noqa: F401

    Base.metadata.create_all(bind=engine)

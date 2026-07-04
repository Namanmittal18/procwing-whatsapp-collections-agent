"""Database configuration for the application."""

from collections.abc import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import settings


DATABASE_URL = settings.database_url

# SQLite only permits a connection to be used by its creating thread by
# default. FastAPI may handle a request in another thread, so this flag is
# required for a local SQLite application.
engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {},
)

SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)


class Base(DeclarativeBase):
    """Base class inherited by every SQLAlchemy model."""


def get_db() -> Generator[Session, None, None]:
    """Provide a database session and always close it after the request."""

    database = SessionLocal()
    try:
        yield database
    finally:
        database.close()

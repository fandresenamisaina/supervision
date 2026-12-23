"""Connexion SQLite (local) ou PostgreSQL (production)."""
from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from .config import get_settings


class Base(DeclarativeBase):
    pass


def normalize(url: str) -> str:
    for prefix in ("postgres://", "postgresql://"):
        if url.startswith(prefix):
            return "postgresql+psycopg://" + url[len(prefix):]
    return url


URL = normalize(get_settings().database_url)
IS_SQLITE = URL.startswith("sqlite")
engine = create_engine(URL, pool_pre_ping=True,
                       connect_args={"check_same_thread": False} if IS_SQLITE else {})
SessionLocal = sessionmaker(engine, expire_on_commit=False)

if IS_SQLITE:
    @event.listens_for(engine, "connect")
    def enable_foreign_keys(connection, _record):
        connection.execute("PRAGMA foreign_keys=ON")


def get_db():
    with SessionLocal() as session:
        yield session


def init_db():
    from . import models  # noqa: F401  (enregistre les tables)

    Base.metadata.create_all(engine)

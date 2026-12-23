"""Database connection."""

from collections.abc import Iterator
from contextlib import contextmanager
from functools import lru_cache

from sqlalchemy import Engine, create_engine, event
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import NullPool

from app.config import get_settings


@lru_cache
def get_engine() -> Engine:
    url = get_settings().database_url
    if url.startswith("sqlite"):  # laptop and unit tests only
        engine = create_engine(url, connect_args={"timeout": 30}, poolclass=NullPool)

        @event.listens_for(engine, "connect")
        def _pragmas(conn, _record):
            conn.execute("PRAGMA journal_mode=WAL")
            conn.execute("PRAGMA foreign_keys=ON")

        return engine
    # prepare_threshold=None keeps psycopg working behind Neon's connection pooler.
    return create_engine(
        url, pool_pre_ping=True, pool_size=5, connect_args={"prepare_threshold": None}
    )


@contextmanager
def session() -> Iterator[Session]:
    """One short transaction: commits on success, rolls back on error."""
    with sessionmaker(get_engine(), expire_on_commit=False).begin() as s:
        yield s

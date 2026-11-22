"""
Unified database client.
Single engine/session management for all database operations.
"""

import time
from contextlib import contextmanager
from loguru import logger

from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import sessionmaker, Session

from core.database.database_models import Base
from utils.exceptions import DatabaseError


# Module-level singletons
_engine = None
_SessionFactory = None


def init_db(connection_string: str):
    """
    Initialize database. Call once at app startup.
    Builds the engine, enables the pgvector extension and creates any missing
    tables. `create_all` never alters existing tables, so schema changes need
    a migration tool (Alembic) or a fresh database.
    """
    global _engine, _SessionFactory, _connection_string

    _connection_string = connection_string
    _engine = create_engine(
        connection_string,
        pool_pre_ping=True,
        pool_recycle=1800,
        connect_args={"prepare_threshold": None},
    )
    _SessionFactory = sessionmaker(bind=_engine)

    with _engine.begin() as conn:
        conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
    Base.metadata.create_all(_engine)

    logger.info("Database initialized")


def get_engine():
    """Get the SQLAlchemy engine."""
    if _engine is None:
        raise DatabaseError("Database not initialized. Call init_db() first.")
    return _engine


def get_session() -> Session:
    """Get a new session. Caller is responsible for closing."""
    if _SessionFactory is None:
        raise DatabaseError("Database not initialized. Call init_db() first.")
    return _SessionFactory()


@contextmanager
def session_scope():
    """Provide a transactional scope around operations."""
    session = get_session()
    try:
        yield session
        session.commit()
    except Exception as e:
        logger.warning(f"Database transaction rolled back: {e}")
        session.rollback()
        raise
    finally:
        session.close()

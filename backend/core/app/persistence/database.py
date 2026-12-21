from __future__ import annotations

import logging
import os
from typing import Optional

from dotenv import load_dotenv
from sqlalchemy.engine import make_url, Engine
from sqlmodel import create_engine, Session
import psycopg

load_dotenv()

logger = logging.getLogger(__name__)

# Imports necessary for sqlmodel model registration.
from app.domain.survey import Survey  # noqa: F401
from app.domain.observation import Observation  # noqa: F401


class Database:
    """Lazy-initialized database engine manager.

    Reads DATABASE_URL from the environment on first use. No side effects
    (engine creation, URL parsing) happen at import time, so the module can be
    imported in test / CI environments where a real database is not configured.

    Usage:
        db = Database()                 # reads DATABASE_URL from env
        engine = db.get_engine()        # creates engine on first call
        session = db.session()          # short-lived SQLModel session

    For dependency injection, instantiate with an explicit URL:
        db = Database("postgresql+psycopg://user:pass@host:5432/db")
    """

    def __init__(self, database_url: Optional[str] = None) -> None:
        self._database_url = database_url
        self._engine: Optional[Engine] = None

    @property
    def database_url(self) -> str:
        if self._database_url is None:
            self._database_url = os.environ.get("DATABASE_URL", "")
        return self._database_url

    @database_url.setter
    def database_url(self, value: Optional[str]) -> None:
        self._database_url = value
        self._engine = None  # force re-creation on next get_engine()

    def resolve_url(self) -> str:
        """Apply the psycopg driver rewrite to a raw postgresql:// URL."""
        url = self.database_url
        if url.startswith("postgresql://"):
            url = url.replace("postgresql://", "postgresql+psycopg://", 1)
        return url

    def get_engine(self) -> Engine:
        """Return the SQLAlchemy engine, creating it lazily on first call.

        Raises:
            RuntimeError: if DATABASE_URL is not configured.
        """
        if self._engine is None:
            url = self.resolve_url()
            if not url:
                raise RuntimeError(
                    "DATABASE_URL is not set. Configure it in your environment "
                    "or .env file, e.g. postgresql+psycopg://user:pass@host:5432/db"
                )
            logger.info("Database driver: %s", make_url(url).drivername)
            self._engine = create_engine(url, echo=True, module=psycopg)
        return self._engine

    def session(self) -> Session:
        """Open a short-lived SQLModel session bound to the engine."""
        return Session(self.get_engine())


# Module-level singleton for backwards compatibility with repositories and Alembic.
db = Database()
DATABASE_URL = db.database_url


def get_engine() -> Engine:
    return db.get_engine()
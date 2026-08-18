"""
Database session management.

Two engines:
  1. `engine` / `SessionLocal` — recommendation engine's own database
  2. `crm_engine` / `CRMSessionLocal` — read-only connection to the in-house CRM database

The CRM database lives on the same PostgreSQL cluster but is a separate database.
The recommendation engine ONLY reads from CRM tables (contracts, deals). It never writes.
"""

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from src.config.settings import settings


# ---------------------------------------------------------------------------
# Recommendation Engine database (read/write)
# ---------------------------------------------------------------------------
engine = create_engine(
    settings.database_url,
    pool_size=10,
    max_overflow=20,
    pool_pre_ping=True,
    echo=False,
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


# ---------------------------------------------------------------------------
# CRM database (read-only)
# ---------------------------------------------------------------------------
crm_engine = create_engine(
    settings.crm_database_url,
    pool_size=5,
    max_overflow=10,
    pool_pre_ping=True,
    echo=False,
)

CRMSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=crm_engine)


# ---------------------------------------------------------------------------
# Base classes
# ---------------------------------------------------------------------------
class Base(DeclarativeBase):
    """Base class for all recommendation engine ORM models."""
    pass


class CRMBase(DeclarativeBase):
    """Base class for read-only CRM ORM models.

    These models map to existing tables in the CRM database.
    They are NEVER used for CREATE/ALTER operations — the CRM
    owns its own schema.
    """
    pass


# ---------------------------------------------------------------------------
# Dependency injection helpers (for FastAPI)
# ---------------------------------------------------------------------------
def get_db():
    """Yield a recommendation engine database session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def get_crm_db():
    """Yield a read-only CRM database session."""
    db = CRMSessionLocal()
    try:
        yield db
    finally:
        db.close()

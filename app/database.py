# ==============================================================================
# MODULE: DATABASE CONNECTION & SESSION FACTORY
# ==============================================================================
# Sets up SQLAlchemy engine, session maker, and model Base class.
# ==============================================================================

from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker
from app.config import settings

# ------------------------------------------------------------------------------
# Task 1: Engine Initialization & Connection Pool Setup
# ------------------------------------------------------------------------------
engine = create_engine(
    settings.DATABASE_URL,
    pool_pre_ping=True
)

# ------------------------------------------------------------------------------
# Task 2: Session Maker & Declarative Model Base
# ------------------------------------------------------------------------------
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


# ------------------------------------------------------------------------------
# Task 3: Dependency Function for FastAPI Route Endpoints
# ------------------------------------------------------------------------------
def get_db():
    """Provides a database session generator with guaranteed closure."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


from pathlib import Path
import os

from sqlalchemy import create_engine, event
from sqlalchemy.orm import (
    sessionmaker,
    declarative_base
)


# ==========================================
# PROJECT AND DATABASE PATHS
# ==========================================

BASE_DIR = Path(__file__).resolve().parents[2]

DATA_DIR = Path(
    os.getenv(
        "FACTORY_DATA_DIR",
        str(BASE_DIR / "data")
    )
).resolve()

DATA_DIR.mkdir(
    parents=True,
    exist_ok=True
)

DB_PATH = DATA_DIR / "smart_factory.db"

DATABASE_URL = f"sqlite:///{DB_PATH.as_posix()}"


# ==========================================
# DATABASE ENGINE
# ==========================================

engine = create_engine(
    DATABASE_URL,

    connect_args={
        "check_same_thread": False,
        "timeout": 30
    },

    pool_pre_ping=True
)


# ==========================================
# SQLITE CONFIGURATION
# ==========================================

@event.listens_for(engine, "connect")
def configure_sqlite(
    dbapi_connection,
    connection_record
):

    cursor = dbapi_connection.cursor()

    try:

        cursor.execute(
            "PRAGMA busy_timeout=30000"
        )

        cursor.execute(
            "PRAGMA journal_mode=WAL"
        )

        cursor.execute(
            "PRAGMA synchronous=NORMAL"
        )

        cursor.execute(
            "PRAGMA foreign_keys=ON"
        )

    finally:

        cursor.close()


# ==========================================
# DATABASE SESSION FACTORY
# ==========================================

SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine
)


# ==========================================
# BASE DATABASE MODEL
# ==========================================

Base = declarative_base()


# ==========================================
# FASTAPI DATABASE DEPENDENCY
# ==========================================

def get_db():

    db = SessionLocal()

    try:

        yield db

    except Exception:

        db.rollback()

        raise

    finally:

        db.close()

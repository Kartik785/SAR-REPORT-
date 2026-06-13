from pathlib import Path
import sqlite3

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

BASE_DIR = Path(__file__).resolve().parents[2]
DATA_DIR = BASE_DIR / "data"
DB_PATH = DATA_DIR / "sar.sqlite3"
DATABASE_URL = f"sqlite:///{DB_PATH.as_posix()}"

_engine: Engine | None = None
_session_factory: sessionmaker[Session] | None = None


def ensure_data_directory() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)


def get_connection() -> sqlite3.Connection:
    ensure_data_directory()
    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row
    return connection


def get_engine() -> Engine:
    global _engine
    if _engine is None:
        ensure_data_directory()
        _engine = create_engine(DATABASE_URL, future=True)
    return _engine


def get_session_factory() -> sessionmaker[Session]:
    global _session_factory
    if _session_factory is None:
        _session_factory = sessionmaker(bind=get_engine(), autoflush=False, autocommit=False, future=True)
    return _session_factory


def get_session() -> Session:
    return get_session_factory()()

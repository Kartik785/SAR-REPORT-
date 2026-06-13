from collections.abc import Iterator

from sqlalchemy.orm import Session

from app.database.connection import get_session


def get_db() -> Iterator[Session]:
    db = get_session()
    try:
        yield db
    finally:
        db.close()
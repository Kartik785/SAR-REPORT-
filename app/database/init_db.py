from app.database.base import Base
from app.database.connection import get_engine
from app.database.models import Alert, Customer, SARReport, Transaction


def init_database() -> None:
    _ = (Customer, Transaction, Alert, SARReport)
    Base.metadata.create_all(bind=get_engine())


if __name__ == "__main__":
    init_database()
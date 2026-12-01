from collections.abc import Generator

from sqlalchemy import URL, create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.engine.interfaces import DBAPIConnection
from sqlalchemy.orm import Session, sessionmaker

from core.config.settings import get_settings


settings = get_settings()
database_url = URL.create(
    "sqlite",
    database=str(settings.resolved_path(settings.sqlite_path)),
)


def enable_sqlite_foreign_keys(
    connection: DBAPIConnection, record: object
) -> None:
    cursor = connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()


def create_sqlite_engine(url: str | URL) -> Engine:
    database_engine = create_engine(
        url,
        connect_args={"check_same_thread": False},
    )
    event.listen(database_engine, "connect", enable_sqlite_foreign_keys)
    return database_engine


engine = create_sqlite_engine(database_url)


SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def get_db() -> Generator[Session, None, None]:
    with SessionLocal() as session:
        yield session

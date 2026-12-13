from collections.abc import Generator
from pathlib import Path
import os

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

# Los tests crean su propio esquema: no ejecutar migraciones ni barridos al arrancar.
os.environ.setdefault("STARTUP_TASKS_ENABLED", "false")

from Main import app
from core.db.base import Base
from core.db.database import create_sqlite_engine, get_db
from core.db import models as _models


@pytest.fixture
def client(tmp_path: Path) -> Generator[TestClient, None, None]:
    engine = create_sqlite_engine(f"sqlite:///{(tmp_path / 'test.sqlite').as_posix()}")
    Base.metadata.create_all(engine)
    testing_session = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)

    def override_get_db():
        with testing_session() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    app.state.testing_session = testing_session
    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.clear()
        del app.state.testing_session
        engine.dispose()


@pytest.fixture
def clean_new_env() -> Generator[None, None, None]:
    existing = set(os.environ)
    yield
    for name in set(os.environ) - existing:
        os.environ.pop(name, None)

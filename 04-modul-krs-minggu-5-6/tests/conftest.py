from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from app.database import Base, get_db
from app.main import app
from app.services.krs_service import seed_krs_data
from app.services.pmb_service import seed_reference_data


def _create_isolated_session(tmp_path, db_name: str, with_krs_seed: bool) -> Generator[Session, None, None]:
    db_file = tmp_path / db_name
    test_engine = create_engine(
        f"sqlite:///{db_file}",
        connect_args={"check_same_thread": False},
    )

    @event.listens_for(Engine, "connect")
    def _enable_sqlite_fk(dbapi_connection, _connection_record) -> None:
        cursor = dbapi_connection.cursor()
        try:
            cursor.execute("PRAGMA foreign_keys=ON")
        finally:
            cursor.close()

    Base.metadata.create_all(bind=test_engine)
    TestingSessionLocal = sessionmaker(
        bind=test_engine,
        autocommit=False,
        autoflush=False,
        class_=Session,
    )

    with TestingSessionLocal() as session:
        seed_reference_data(session)
        if with_krs_seed:
            seed_krs_data(session)
        yield session

    Base.metadata.drop_all(bind=test_engine)
    test_engine.dispose()


@pytest.fixture()
def db_session(tmp_path) -> Generator[Session, None, None]:
    """Database terisolasi untuk pengujian PMB (hanya master prodi & jalur masuk)."""
    yield from _create_isolated_session(tmp_path, "test_pmb.db", with_krs_seed=False)


@pytest.fixture()
def client(db_session: Session) -> Generator[TestClient, None, None]:
    """TestClient FastAPI untuk pengujian PMB."""
    def _override_get_db() -> Generator[Session, None, None]:
        yield db_session

    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture()
def krs_db_session(tmp_path) -> Generator[Session, None, None]:
    """Database terisolasi lengkap dengan seed data KRS."""
    yield from _create_isolated_session(tmp_path, "test_krs.db", with_krs_seed=True)


@pytest.fixture()
def krs_client(krs_db_session: Session) -> Generator[TestClient, None, None]:
    """TestClient FastAPI untuk pengujian modul KRS."""
    def _override_get_db() -> Generator[Session, None, None]:
        yield krs_db_session

    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()

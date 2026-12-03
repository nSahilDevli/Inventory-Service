"""Pytest fixtures with Neon-backed rollback isolation."""

import os

import pytest
from dotenv import load_dotenv
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

load_dotenv()

if not os.getenv("NEON_DB_CONNECTION_STRING"):
    pytest.skip(
        "NEON_DB_CONNECTION_STRING is not set. Add it to .env to run API tests.",
        allow_module_level=True,
    )

from app.db import engine, get_db, init_db  # noqa: E402
from app.main import app  # noqa: E402

init_db()

TestingSession = sessionmaker(bind=engine, autoflush=True, autocommit=False)


@pytest.fixture()
def db_session() -> Session:
    connection = engine.connect()
    transaction = connection.begin()
    session = TestingSession(bind=connection)
    yield session
    session.close()
    transaction.rollback()
    connection.close()


@pytest.fixture()
def client(db_session: Session) -> TestClient:
    def override_get_db():
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture()
def seed_warehouse(client: TestClient) -> str:
    wid = "WH-TEST"
    response = client.post(
        "/api/v1/warehouses",
        json={"warehouses": [{"warehouseId": wid, "name": "Test warehouse"}]},
    )
    assert response.status_code == 201
    return wid


@pytest.fixture()
def seed_position(client: TestClient, seed_warehouse: str) -> tuple[str, str]:
    pid = "PROD-TEST"
    response = client.post(
        "/api/v1/inventory",
        json={
            "positions": [
                {
                    "productId": pid,
                    "warehouseId": seed_warehouse,
                    "onHand": 50,
                    "reorderPoint": 10,
                }
            ]
        },
    )
    assert response.status_code == 201
    return pid, seed_warehouse
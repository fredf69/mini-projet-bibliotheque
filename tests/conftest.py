from collections.abc import Iterator
from datetime import date
import sqlite3

from fastapi.testclient import TestClient
import pytest

from bibliotheque import clock, db
from bibliotheque.main import app


@pytest.fixture(autouse=True)
def frozen_date(monkeypatch: pytest.MonkeyPatch) -> date:
    fixed_date = date(2026, 1, 20)
    monkeypatch.setattr(clock, "today", lambda: fixed_date)
    return fixed_date


@pytest.fixture
def database() -> Iterator[sqlite3.Connection]:
    connection = db.connect_database(":memory:")
    try:
        db.init_db(connection)
        yield connection
    finally:
        connection.close()


@pytest.fixture
def client(database: sqlite3.Connection) -> Iterator[TestClient]:
    previous_database = getattr(app.state, "database", None)
    app.state.database = database
    with TestClient(app) as test_client:
        yield test_client
    if previous_database is None:
        del app.state.database
    else:
        app.state.database = previous_database
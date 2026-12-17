import re
import sqlite3
from datetime import date, datetime, timezone
from unittest.mock import Mock

from fastapi.testclient import TestClient
import pytest

from bibliotheque import clock, db
from bibliotheque.clock import today as clock_today


def test_health_returns_200_and_ok_status(client: TestClient) -> None:
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_health_rejects_unknown_query_parameter_in_french(client: TestClient) -> None:
    response = client.get("/health?unexpected=1")

    assert response.status_code == 422
    body = response.json()
    assert isinstance(body, dict)
    assert set(body) == {"detail"}
    assert isinstance(body["detail"], str)
    assert body["detail"].strip()
    assert any(
        word in body["detail"].casefold()
        for word in ("paramètre", "requête", "inconnu", "invalide", "autorisé")
    )


@pytest.mark.parametrize(
    ("method", "path", "status_code", "french_words"),
    [
        ("GET", "/absent", 404, ("introuvable", "inconnu", "trouvé", "trouvée", "existe")),
        ("POST", "/health", 405, ("méthode", "autorisé", "autorisée", "permise")),
    ],
)
def test_http_errors_are_in_french(
    client: TestClient,
    method: str,
    path: str,
    status_code: int,
    french_words: tuple[str, ...],
) -> None:
    response = client.request(method, path)

    assert response.status_code == status_code
    body = response.json()
    assert isinstance(body, dict)
    assert set(body) == {"detail"}
    assert isinstance(body["detail"], str)
    assert any(word in body["detail"].casefold() for word in french_words)


@pytest.mark.parametrize("path", ["/openapi.json", "/docs"])
def test_technical_routes_reject_unknown_query_parameter_in_french(
    client: TestClient, path: str
) -> None:
    response = client.get(path, params={"unexpected": "1"})

    assert response.status_code == 422
    body = response.json()
    assert isinstance(body, dict)
    assert set(body) == {"detail"}
    assert isinstance(body["detail"], str)
    assert any(
        word in body["detail"].casefold()
        for word in ("paramètre", "requête", "inconnu", "invalide", "autorisé")
    )


def test_clock_today_uses_utc_date(monkeypatch: pytest.MonkeyPatch) -> None:
    fake_datetime = Mock()
    fake_datetime.now.return_value = datetime(2026, 1, 1, 0, 30, tzinfo=timezone.utc)
    monkeypatch.setattr(clock, "datetime", fake_datetime)

    assert clock_today() == date(2026, 1, 1)
    fake_datetime.now.assert_called_once_with(timezone.utc)


def test_database_uses_memory_and_enables_foreign_keys(
    database: sqlite3.Connection,
) -> None:
    assert database.execute("PRAGMA database_list").fetchone()[2] == ""
    assert database.execute("PRAGMA foreign_keys").fetchone()[0] == 1


@pytest.mark.parametrize(
    ("table", "expected_columns"),
    [
        (
            "books",
            {
                "id": ("INTEGER", 0, None, 1),
                "isbn": ("TEXT", 1, None, 0),
                "title": ("TEXT", 1, None, 0),
                "author": ("TEXT", 1, None, 0),
                "year": ("INTEGER", 1, None, 0),
                "copies": ("INTEGER", 1, None, 0),
                "deleted": ("INTEGER", 1, "0", 0),
            },
        ),
        (
            "members",
            {
                "id": ("INTEGER", 0, None, 1),
                "name": ("TEXT", 1, None, 0),
                "email": ("TEXT", 1, None, 0),
                "deleted": ("INTEGER", 1, "0", 0),
            },
        ),
        (
            "loans",
            {
                "id": ("INTEGER", 0, None, 1),
                "book_id": ("INTEGER", 1, None, 0),
                "member_id": ("INTEGER", 1, None, 0),
                "borrowed_on": ("TEXT", 1, None, 0),
                "due_on": ("TEXT", 1, None, 0),
                "returned_on": ("TEXT", 0, None, 0),
                "penalty_cents": ("INTEGER", 0, None, 0),
            },
        ),
    ],
)
def test_schema_has_expected_columns(
    database: sqlite3.Connection,
    table: str,
    expected_columns: dict[str, tuple[str, int, str | None, int]],
) -> None:
    columns = database.execute(
        "SELECT name, type, \"notnull\", dflt_value, pk FROM pragma_table_info(?)",
        (table,),
    ).fetchall()

    assert {row[0]: tuple(row[1:]) for row in columns} == expected_columns


@pytest.mark.parametrize("table", ["books", "members", "loans"])
def test_schema_uses_autoincrement_without_business_checks(
    database: sqlite3.Connection, table: str
) -> None:
    schema = database.execute(
        "SELECT sql FROM sqlite_master WHERE type = 'table' AND name = ?", (table,)
    ).fetchone()

    assert schema is not None
    assert re.search(r"\bAUTOINCREMENT\b", schema[0], re.IGNORECASE)
    assert not re.search(r"\bCHECK\s*\(", schema[0], re.IGNORECASE)


@pytest.mark.parametrize(
    ("table", "expected_indexes"),
    [
        ("books", ["books_active_isbn_unique"]),
        ("members", []),
        ("loans", []),
    ],
)
def test_schema_has_expected_unique_business_indexes(
    database: sqlite3.Connection, table: str, expected_indexes: list[str]
) -> None:
    indexes = database.execute(
        "SELECT name FROM pragma_index_list(?) WHERE \"unique\" = 1", (table,)
    ).fetchall()

    assert [row[0] for row in indexes] == expected_indexes


def test_loans_have_restrictive_foreign_keys(database: sqlite3.Connection) -> None:
    foreign_keys = database.execute("PRAGMA foreign_key_list(loans)").fetchall()

    assert {(row[2], row[3], row[4], row[6]) for row in foreign_keys} == {
        ("books", "book_id", "id", "RESTRICT"),
        ("members", "member_id", "id", "RESTRICT"),
    }


def test_schema_initialization_preserves_existing_data(
    database: sqlite3.Connection,
) -> None:
    database.execute("INSERT INTO members (name, email) VALUES (?, ?)", ("A", "a@b"))
    database.commit()

    db.init_db(database)

    assert database.execute("SELECT name, email FROM members").fetchall() == [
        ("A", "a@b")
    ]
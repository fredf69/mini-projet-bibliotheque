import sqlite3
from typing import Any

from fastapi.testclient import TestClient
from httpx import Response as HTTPXResponse
import pytest


pytestmark = pytest.mark.usefixtures("database")

BOOK_FIELDS = {"isbn", "title", "author", "year", "copies"}
BOOK_RESPONSE_FIELDS = BOOK_FIELDS | {"id", "available_copies"}
VALID_BOOK = {
    "isbn": "1234567890",
    "title": "Le livre",
    "author": "Un auteur",
    "year": 2020,
    "copies": 2,
}


def assert_error(
    response: HTTPXResponse, status_code: int, french_terms: tuple[str, ...]
) -> None:
    assert response.status_code == status_code
    body = response.json()
    assert set(body) == {"detail"}
    assert isinstance(body["detail"], str)
    assert body["detail"].strip()
    assert any(term in body["detail"].casefold() for term in french_terms)


def create_book(client: TestClient, payload: dict[str, Any]) -> dict[str, Any]:
    response = client.post("/books", json=payload)

    assert response.status_code == 201
    book = response.json()
    assert set(book) == BOOK_RESPONSE_FIELDS
    assert isinstance(book["id"], int)
    assert book == {
        "id": book["id"],
        "isbn": payload["isbn"],
        "title": payload["title"].strip(),
        "author": payload["author"].strip(),
        "year": payload["year"],
        "copies": payload["copies"],
        "available_copies": payload["copies"],
    }
    return book


def get_book(client: TestClient, book_id: int) -> dict[str, Any]:
    response = client.get(f"/books/{book_id}")

    assert response.status_code == 200
    book = response.json()
    assert set(book) == BOOK_RESPONSE_FIELDS
    return book


def changed_payload(changes: dict[str, Any]) -> dict[str, Any]:
    payload = VALID_BOOK.copy()
    omitted_field = changes.get("omit")
    if omitted_field is not None:
        payload.pop(omitted_field)
    payload.update({key: value for key, value in changes.items() if key != "omit"})
    return payload


@pytest.mark.parametrize(
    ("isbn", "digit_count"),
    [
        ("12-3-4567890", 10),
        ("9-876-543210987", 13),
    ],
)
def test_create_book_accepts_isbn_with_10_or_13_digits_and_preserves_it(
    client: TestClient, isbn: str, digit_count: int
) -> None:
    payload = {**VALID_BOOK, "isbn": isbn}

    book = create_book(client, payload)

    assert len(isbn.replace("-", "")) == digit_count
    assert book["isbn"] == isbn


def test_create_book_trims_title_and_author(client: TestClient) -> None:
    payload = {**VALID_BOOK, "title": "  Titre  ", "author": "  Auteur  "}

    book = create_book(client, payload)

    assert book["title"] == "Titre"
    assert book["author"] == "Auteur"


@pytest.mark.parametrize(
    "isbn",
    [
        "123456789",
        "123-456-789",
        "12345678901",
        "123456789012",
        "12345678901234",
        "123456789 ",
        "12345A7890",
        "1234567890/",
        "",
        1234567890,
    ],
)
def test_create_book_rejects_invalid_isbn_without_mutation(
    client: TestClient, isbn: Any
) -> None:
    response = client.post("/books", json={**VALID_BOOK, "isbn": isbn})

    assert_error(response, 422, ("invalide", "isbn", "champ", "donnée", "obligatoire"))
    listing = client.get("/books")
    assert listing.status_code == 200
    assert listing.json() == []


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("title", ""),
        ("title", "   "),
        ("title", 12),
        ("author", ""),
        ("author", "   "),
        ("author", None),
    ],
)
def test_create_book_rejects_empty_or_non_text_title_and_author(
    client: TestClient, field: str, value: Any
) -> None:
    response = client.post("/books", json={**VALID_BOOK, field: value})

    assert_error(response, 422, ("invalide", "obligatoire", "vide", field))
    listing = client.get("/books")
    assert listing.status_code == 200
    assert listing.json() == []


@pytest.mark.parametrize("field", ["isbn", "title", "author", "year", "copies"])
def test_create_book_rejects_missing_required_field(
    client: TestClient, field: str
) -> None:
    payload = {key: value for key, value in VALID_BOOK.items() if key != field}

    response = client.post("/books", json=payload)

    assert_error(response, 422, ("invalide", "obligatoire", "champ", field))
    listing = client.get("/books")
    assert listing.status_code == 200
    assert listing.json() == []


def test_create_book_rejects_additional_field(client: TestClient) -> None:
    response = client.post("/books", json={**VALID_BOOK, "unexpected": "value"})

    assert_error(response, 422, ("invalide", "champ", "supplémentaire", "inconnu"))
    listing = client.get("/books")
    assert listing.status_code == 200
    assert listing.json() == []


@pytest.mark.parametrize("year", [1449, 2027, "2026", 2026.5, True])
def test_create_book_rejects_year_outside_range_or_not_a_strict_integer(
    client: TestClient, year: Any
) -> None:
    response = client.post("/books", json={**VALID_BOOK, "year": year})

    assert_error(response, 422, ("année", "invalide", "entier", "champ", "donnée"))
    listing = client.get("/books")
    assert listing.status_code == 200
    assert listing.json() == []


def test_create_book_rejects_missing_year(client: TestClient) -> None:
    payload = {key: value for key, value in VALID_BOOK.items() if key != "year"}

    response = client.post("/books", json=payload)

    assert_error(response, 422, ("année", "invalide", "obligatoire", "champ"))
    listing = client.get("/books")
    assert listing.status_code == 200
    assert listing.json() == []


@pytest.mark.parametrize("copies", [None, 0, -1, 1.5, "2", True])
def test_create_book_rejects_invalid_copies(client: TestClient, copies: Any) -> None:
    response = client.post("/books", json={**VALID_BOOK, "copies": copies})

    assert_error(response, 422, ("exemplaire", "invalide", "entier", "champ", "donnée"))
    listing = client.get("/books")
    assert listing.status_code == 200
    assert listing.json() == []


def test_create_book_rejects_missing_copies(client: TestClient) -> None:
    payload = {key: value for key, value in VALID_BOOK.items() if key != "copies"}

    response = client.post("/books", json=payload)

    assert_error(response, 422, ("exemplaire", "invalide", "obligatoire", "champ"))
    listing = client.get("/books")
    assert listing.status_code == 200
    assert listing.json() == []


@pytest.mark.parametrize(
    ("year", "copies"),
    [(1450, 1), (2026, 1)],
)
def test_create_book_accepts_year_boundaries_and_one_copy(
    client: TestClient, frozen_date: Any, year: int, copies: int
) -> None:
    payload = {**VALID_BOOK, "year": year, "copies": copies}

    book = create_book(client, payload)

    assert frozen_date.year == 2026
    assert book["year"] == year
    assert book["copies"] == 1
    assert book["available_copies"] == 1


def test_list_books_returns_empty_then_created_books_in_id_order(client: TestClient) -> None:
    empty_response = client.get("/books")
    assert empty_response.status_code == 200
    assert empty_response.json() == []

    first = create_book(client, VALID_BOOK)
    second_payload = {**VALID_BOOK, "isbn": "0987654321", "title": "Deuxième livre"}
    second = create_book(client, second_payload)

    response = client.get("/books")

    assert response.status_code == 200
    assert response.json() == [first, second]


def test_get_book_returns_existing_book(client: TestClient) -> None:
    created = create_book(client, VALID_BOOK)

    assert get_book(client, created["id"]) == created


def test_get_unknown_book_returns_french_404(client: TestClient) -> None:
    response = client.get("/books/999999")

    assert_error(response, 404, ("introuvable", "inconnu", "livre", "existe"))


def test_replace_book_returns_complete_trimmed_representation(client: TestClient) -> None:
    created = create_book(client, VALID_BOOK)
    replacement = {
        "isbn": "978-1234567890",
        "title": "  Titre remplacé  ",
        "author": "  Auteur remplacé  ",
        "year": 1450,
        "copies": 1,
    }

    response = client.put(f"/books/{created['id']}", json=replacement)

    assert response.status_code == 200
    updated = response.json()
    assert set(updated) == BOOK_RESPONSE_FIELDS
    assert updated == {
        "id": created["id"],
        "isbn": replacement["isbn"],
        "title": "Titre remplacé",
        "author": "Auteur remplacé",
        "year": 1450,
        "copies": 1,
        "available_copies": 1,
    }
    assert get_book(client, created["id"]) == updated


def test_replace_unknown_book_returns_french_404(client: TestClient) -> None:
    response = client.put("/books/999999", json=VALID_BOOK)

    assert_error(response, 404, ("introuvable", "inconnu", "livre", "existe"))


@pytest.mark.parametrize(
    "changes",
    [
        {"omit": "isbn"},
        {"omit": "title"},
        {"omit": "author"},
        {"omit": "year"},
        {"omit": "copies"},
        {"unexpected": "value"},
        {"isbn": 1234567890},
        {"title": 12},
        {"author": None},
        {"year": "2026"},
        {"year": True},
        {"copies": "2"},
        {"copies": False},
    ],
    ids=[
        "missing-isbn", "missing-title", "missing-author", "missing-year", "missing-copies",
        "extra-field", "isbn-wrong-type", "title-wrong-type", "author-wrong-type",
        "year-string", "year-boolean", "copies-string", "copies-boolean",
    ],
)
def test_replace_rejects_incomplete_extra_or_wrongly_typed_body_without_mutation(
    client: TestClient, changes: dict[str, Any]
) -> None:
    original = create_book(client, VALID_BOOK)
    payload = changed_payload(changes)

    response = client.put(f"/books/{original['id']}", json=payload)

    assert_error(response, 422, ("invalide", "obligatoire", "champ", "donnée", "isbn", "année", "exemplaire"))
    assert get_book(client, original["id"]) == original


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("isbn", "12345678901"),
        ("title", ""),
        ("title", "   "),
        ("author", ""),
        ("author", "   "),
        ("year", 1449),
        ("year", 2027),
        ("year", 2026.5),
        ("copies", None),
        ("copies", 0),
        ("copies", -1),
        ("copies", 1.5),
    ],
)
def test_replace_rejects_invalid_field_without_mutation(
    client: TestClient, field: str, value: Any
) -> None:
    original = create_book(client, VALID_BOOK)

    response = client.put(
        f"/books/{original['id']}", json={**VALID_BOOK, field: value}
    )

    assert_error(response, 422, ("invalide", "obligatoire", "vide", "champ", "isbn", "année", "exemplaire", field))
    assert get_book(client, original["id"]) == original


def test_create_duplicate_normalized_isbn_returns_409_without_mutation(
    client: TestClient,
) -> None:
    original = create_book(client, VALID_BOOK)
    duplicate = {**VALID_BOOK, "isbn": "12-345-67890", "title": "Doublon"}

    response = client.post("/books", json=duplicate)

    assert_error(response, 409, ("isbn", "déjà", "unique", "existe", "doublon"))
    listing = client.get("/books")
    assert listing.status_code == 200
    assert listing.json() == [original]


def test_replace_with_another_active_normalized_isbn_returns_409_without_mutation(
    client: TestClient,
) -> None:
    original = create_book(client, VALID_BOOK)
    other_payload = {**VALID_BOOK, "isbn": "0987654321", "title": "Autre livre"}
    other = create_book(client, other_payload)
    replacement = {**other_payload, "isbn": "09-876-54321", "title": "Modifié"}

    response = client.put(f"/books/{original['id']}", json=replacement)

    assert_error(response, 409, ("isbn", "déjà", "unique", "existe", "doublon"))
    assert get_book(client, original["id"]) == original
    assert get_book(client, other["id"]) == other


def test_delete_book_returns_204_without_body_and_then_404(client: TestClient) -> None:
    created = create_book(client, VALID_BOOK)

    response = client.delete(f"/books/{created['id']}")

    assert response.status_code == 204
    assert response.content == b""
    assert response.text == ""
    assert_error(
        client.get(f"/books/{created['id']}"),
        404,
        ("introuvable", "inconnu", "livre", "existe"),
    )


def test_delete_unknown_book_returns_french_404(client: TestClient) -> None:
    response = client.delete("/books/999999")

    assert_error(response, 404, ("introuvable", "inconnu", "livre", "existe"))


def test_deleted_book_releases_normalized_isbn_without_reusing_id(
    client: TestClient,
) -> None:
    original = create_book(client, VALID_BOOK)
    deletion = client.delete(f"/books/{original['id']}")
    assert deletion.status_code == 204
    assert deletion.content == b""

    replacement_payload = {**VALID_BOOK, "isbn": "1-2345-67890"}
    replacement = create_book(client, replacement_payload)

    assert replacement["id"] != original["id"]
    assert replacement["id"] > original["id"]
    assert replacement["isbn"] == replacement_payload["isbn"]


def test_active_isbn_partial_unique_index_enforces_normalized_isbn(
    database: sqlite3.Connection,
) -> None:
    index = database.execute(
        "SELECT sql FROM sqlite_master WHERE type = 'index' AND name = ?",
        ("books_active_isbn_unique",),
    ).fetchone()

    assert index is not None, "L'index unique partiel des ISBN actifs est absent."
    normalized_sql = " ".join(index[0].casefold().split())
    assert "create unique index" in normalized_sql
    assert "on books (replace(isbn, '-', '')) where deleted = 0" in normalized_sql

    first_values = ("1234567890", "Premier livre", "Auteur", 2020, 1)
    duplicate_values = ("12-345-67890", "Doublon", "Auteur", 2020, 1)
    database.execute(
        "INSERT INTO books (isbn, title, author, year, copies) VALUES (?, ?, ?, ?, ?)",
        first_values,
    )

    with pytest.raises(sqlite3.IntegrityError):
        database.execute(
            "INSERT INTO books (isbn, title, author, year, copies) VALUES (?, ?, ?, ?, ?)",
            duplicate_values,
        )

    database.execute("UPDATE books SET deleted = 1 WHERE isbn = ?", (first_values[0],))
    database.execute(
        "INSERT INTO books (isbn, title, author, year, copies) VALUES (?, ?, ?, ?, ?)",
        duplicate_values,
    )
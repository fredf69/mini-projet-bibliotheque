import sqlite3

from fastapi import HTTPException

from bibliotheque import clock, db
from bibliotheque.schemas import BookInput


BOOK_NOT_FOUND = "Livre introuvable."
DUPLICATE_ISBN = "Cet ISBN existe déjà."


def list_books(connection: sqlite3.Connection) -> list[dict[str, int | str]]:
    return db.list_active_books(connection)


def get_book(connection: sqlite3.Connection, book_id: int) -> dict[str, int | str]:
    book = db.get_active_book(connection, book_id)
    if book is None:
        raise HTTPException(status_code=404, detail=BOOK_NOT_FOUND)
    return book


def create_book(
    connection: sqlite3.Connection, payload: BookInput
) -> dict[str, int | str]:
    _validate_current_year(payload)
    book = payload.model_dump()
    try:
        with db.write_transaction(connection):
            if db.active_isbn_exists(connection, payload.isbn.replace("-", "")):
                raise HTTPException(status_code=409, detail=DUPLICATE_ISBN)
            book_id = db.insert_book(connection, book)
            created = db.get_active_book(connection, book_id)
            if created is None:
                raise RuntimeError("Livre créé introuvable")
            return created
    except sqlite3.IntegrityError as exc:
        raise HTTPException(status_code=409, detail=DUPLICATE_ISBN) from exc
    except sqlite3.OperationalError as exc:
        raise _database_unavailable() from exc


def replace_book(
    connection: sqlite3.Connection, book_id: int, payload: BookInput
) -> dict[str, int | str]:
    _validate_current_year(payload)
    book = payload.model_dump()
    try:
        with db.write_transaction(connection):
            if db.get_active_book(connection, book_id) is None:
                raise HTTPException(status_code=404, detail=BOOK_NOT_FOUND)
            if db.active_isbn_exists(
                connection, payload.isbn.replace("-", ""), excluding_id=book_id
            ):
                raise HTTPException(status_code=409, detail=DUPLICATE_ISBN)
            if payload.copies < db.count_open_loans(connection, book_id):
                raise HTTPException(
                    status_code=409,
                    detail=(
                        "Le nombre d'exemplaires ne peut pas être inférieur "
                        "au nombre de prêts en cours."
                    ),
                )
            db.update_book(connection, book_id, book)
            updated = db.get_active_book(connection, book_id)
            if updated is None:
                raise RuntimeError("Livre modifié introuvable")
            return updated
    except sqlite3.IntegrityError as exc:
        raise HTTPException(status_code=409, detail=DUPLICATE_ISBN) from exc
    except sqlite3.OperationalError as exc:
        raise _database_unavailable() from exc


def delete_book(connection: sqlite3.Connection, book_id: int) -> None:
    try:
        with db.write_transaction(connection):
            if db.get_active_book(connection, book_id) is None:
                raise HTTPException(status_code=404, detail=BOOK_NOT_FOUND)
            if db.count_open_loans(connection, book_id) > 0:
                raise HTTPException(
                    status_code=409,
                    detail="Un livre ayant un prêt en cours ne peut pas être supprimé.",
                )
            db.soft_delete_book(connection, book_id)
    except sqlite3.OperationalError as exc:
        raise _database_unavailable() from exc


def _validate_current_year(payload: BookInput) -> None:
    if payload.year > clock.today().year:
        raise HTTPException(status_code=422, detail="Année invalide.")


def _database_unavailable() -> HTTPException:
    return HTTPException(
        status_code=503,
        detail="Base de données temporairement indisponible.",
    )
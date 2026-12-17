from collections.abc import Iterator
from contextlib import contextmanager
import sqlite3


def connect_database(database: str) -> sqlite3.Connection:
    connection = sqlite3.connect(
        database, timeout=5.0, uri=True, check_same_thread=False
    )
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def init_db(connection: sqlite3.Connection) -> None:
    statements = (
        """
        CREATE TABLE IF NOT EXISTS books (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            isbn TEXT NOT NULL,
            title TEXT NOT NULL,
            author TEXT NOT NULL,
            year INTEGER NOT NULL,
            copies INTEGER NOT NULL,
            deleted INTEGER NOT NULL DEFAULT 0
        )
        """,
        """
        CREATE UNIQUE INDEX IF NOT EXISTS books_active_isbn_unique
            ON books (replace(isbn, '-', '')) WHERE deleted = 0
        """,
        """
        CREATE TABLE IF NOT EXISTS members (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT COLLATE BINARY NOT NULL,
            deleted INTEGER NOT NULL DEFAULT 0
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS loans (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            book_id INTEGER NOT NULL REFERENCES books(id) ON DELETE RESTRICT,
            member_id INTEGER NOT NULL REFERENCES members(id) ON DELETE RESTRICT,
            borrowed_on TEXT NOT NULL,
            due_on TEXT NOT NULL,
            returned_on TEXT,
            penalty_cents INTEGER
        )
        """,
        "CREATE INDEX IF NOT EXISTS loans_book_open ON loans (book_id, returned_on)",
        "CREATE INDEX IF NOT EXISTS loans_member_open ON loans (member_id, returned_on)",
    )
    for statement in statements:
        connection.execute(statement)


@contextmanager
def write_transaction(connection: sqlite3.Connection) -> Iterator[None]:
    try:
        connection.execute("BEGIN IMMEDIATE")
        yield
        connection.commit()
    except BaseException:
        if connection.in_transaction:
            connection.rollback()
        raise


def get_active_book(
    connection: sqlite3.Connection, book_id: int
) -> dict[str, int | str] | None:
    row = connection.execute(
        """
        SELECT b.id, b.isbn, b.title, b.author, b.year, b.copies,
               b.copies - (
                   SELECT COUNT(*) FROM loans l
                   WHERE l.book_id = b.id AND l.returned_on IS NULL
               ) AS available_copies
        FROM books b
        WHERE b.id = ? AND b.deleted = 0
        """,
        (book_id,),
    ).fetchone()
    return dict(zip(
        ("id", "isbn", "title", "author", "year", "copies", "available_copies"),
        row,
    )) if row is not None else None


def list_active_books(connection: sqlite3.Connection) -> list[dict[str, int | str]]:
    rows = connection.execute(
        """
        SELECT b.id, b.isbn, b.title, b.author, b.year, b.copies,
               b.copies - (
                   SELECT COUNT(*) FROM loans l
                   WHERE l.book_id = b.id AND l.returned_on IS NULL
               ) AS available_copies
        FROM books b
        WHERE b.deleted = 0
        ORDER BY b.id ASC
        """
    ).fetchall()
    fields = ("id", "isbn", "title", "author", "year", "copies", "available_copies")
    return [dict(zip(fields, row)) for row in rows]


def active_isbn_exists(
    connection: sqlite3.Connection, normalized_isbn: str, excluding_id: int | None = None
) -> bool:
    row = connection.execute(
        """
        SELECT 1 FROM books
        WHERE deleted = 0
          AND replace(isbn, '-', '') = ?
          AND (? IS NULL OR id != ?)
        LIMIT 1
        """,
        (normalized_isbn, excluding_id, excluding_id),
    ).fetchone()
    return row is not None


def insert_book(
    connection: sqlite3.Connection, book: dict[str, int | str]
) -> int:
    cursor = connection.execute(
        """
        INSERT INTO books (isbn, title, author, year, copies)
        VALUES (?, ?, ?, ?, ?)
        """,
        (book["isbn"], book["title"], book["author"], book["year"], book["copies"]),
    )
    return cursor.lastrowid


def count_open_loans(connection: sqlite3.Connection, book_id: int) -> int:
    row = connection.execute(
        "SELECT COUNT(*) FROM loans WHERE book_id = ? AND returned_on IS NULL",
        (book_id,),
    ).fetchone()
    return row[0]


def update_book(
    connection: sqlite3.Connection, book_id: int, book: dict[str, int | str]
) -> None:
    connection.execute(
        """
        UPDATE books
        SET isbn = ?, title = ?, author = ?, year = ?, copies = ?
        WHERE id = ? AND deleted = 0
        """,
        (
            book["isbn"],
            book["title"],
            book["author"],
            book["year"],
            book["copies"],
            book_id,
        ),
    )


def soft_delete_book(connection: sqlite3.Connection, book_id: int) -> None:
    connection.execute("UPDATE books SET deleted = 1 WHERE id = ? AND deleted = 0", (book_id,))
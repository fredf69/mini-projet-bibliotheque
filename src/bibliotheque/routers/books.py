import sqlite3
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, Request, Response

from bibliotheque.dependencies import get_database
from bibliotheque.schemas import BookInput, BookResponse, MAX_SQLITE_INTEGER
from bibliotheque.services import books


router = APIRouter(prefix="/books", tags=["books"])


@router.post("", response_model=BookResponse, status_code=201)
def create_book(
    payload: BookInput,
    connection: Annotated[sqlite3.Connection, Depends(get_database)],
) -> dict[str, int | str]:
    return books.create_book(connection, payload)


@router.get("", response_model=list[BookResponse])
def list_books(
    request: Request,
    connection: Annotated[sqlite3.Connection, Depends(get_database)],
) -> list[dict[str, int | str]]:
    if request.query_params:
        raise HTTPException(status_code=422, detail="Paramètre de requête inconnu.")
    return books.list_books(connection)


@router.get("/{book_id}", response_model=BookResponse)
def get_book(
    book_id: Annotated[int, Path(gt=0, le=MAX_SQLITE_INTEGER)],
    connection: Annotated[sqlite3.Connection, Depends(get_database)],
) -> dict[str, int | str]:
    return books.get_book(connection, book_id)


@router.put("/{book_id}", response_model=BookResponse)
def replace_book(
    book_id: Annotated[int, Path(gt=0, le=MAX_SQLITE_INTEGER)],
    payload: BookInput,
    connection: Annotated[sqlite3.Connection, Depends(get_database)],
) -> dict[str, int | str]:
    return books.replace_book(connection, book_id, payload)


@router.delete("/{book_id}", status_code=204)
def delete_book(
    book_id: Annotated[int, Path(gt=0, le=MAX_SQLITE_INTEGER)],
    connection: Annotated[sqlite3.Connection, Depends(get_database)],
) -> Response:
    books.delete_book(connection, book_id)
    return Response(status_code=204)
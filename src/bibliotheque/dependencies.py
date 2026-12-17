import os
from collections.abc import Iterator
from pathlib import Path
import sqlite3

from fastapi import Request

from bibliotheque import db


def get_database(request: Request) -> Iterator[sqlite3.Connection]:
    test_connection = getattr(request.app.state, "database", None)
    if test_connection is not None:
        yield test_connection
        return

    configured_path = os.environ.get("BIBLIOTHEQUE_DB_PATH")
    if configured_path is None:
        configured_path = str(Path.home() / ".bibliotheque" / "bibliotheque.db")
    database_path = Path(configured_path).expanduser()
    if configured_path != ":memory:":
        database_path.parent.mkdir(parents=True, exist_ok=True)
    connection = db.connect_database(str(database_path))
    try:
        db.init_db(connection)
        yield connection
    finally:
        connection.close()
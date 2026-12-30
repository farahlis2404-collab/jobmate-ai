"""F1 remaining review items: backup row counts handle any table name safely."""

import sqlite3

from src.db import database


def test_table_counts_handles_names_with_quotes(tmp_path):
    path = tmp_path / "odd_names.db"
    connection = sqlite3.connect(path)
    connection.execute('CREATE TABLE "we""ird" (id INTEGER)')
    connection.execute('INSERT INTO "we""ird" (id) VALUES (1), (2)')
    connection.execute("CREATE TABLE plain (id INTEGER)")
    connection.commit()

    counts = database._table_counts(connection)
    connection.close()

    assert counts == {"we\"ird": 2, "plain": 0}

import sqlite3

from contextlib import closing


def validate_snapshot(snapshot):

    if not isinstance(snapshot, bytes):
        raise ValueError("Nieprawidlowy format kopii.")

    if not snapshot.startswith(b"SQLite format 3\x00"):
        raise ValueError("Nieprawidlowy naglowek SQLite.")

    with closing(sqlite3.connect(":memory:")) as conn:

        conn.deserialize(snapshot)
        conn.execute("PRAGMA trusted_schema = OFF")
        conn.execute("PRAGMA query_only = ON")

        if conn.execute(
            "PRAGMA integrity_check"
        ).fetchall() != [("ok",)]:
            raise ValueError("Uszkodzona baza danych.")

        if conn.execute(
            "PRAGMA foreign_key_check"
        ).fetchall():
            raise ValueError("Nieprawidlowe powiazania.")

    return True

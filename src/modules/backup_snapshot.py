import sqlite3

from contextlib import closing
from modules.database import get_connection


def create_snapshot():

    with closing(get_connection()) as source:

        with closing(sqlite3.connect(":memory:")) as target:

            source.backup(target)

            integrity = target.execute(
                "PRAGMA integrity_check"
            ).fetchall()

            if integrity != [("ok",)]:
                raise ValueError("Nieprawidlowa integralnosc kopii.")

            errors = target.execute(
                "PRAGMA foreign_key_check"
            ).fetchall()

            if errors:
                raise ValueError("Nieprawidlowe powiazania rekordow.")

            return target.serialize()

import sqlite3

from pathlib import Path
from contextlib import closing

from modules.backup_crypto import decrypt_backup
from modules.backup_recovery import recover_backup_key
from modules.backup_validation import validate_snapshot
from modules.backup_schema import validate_schema


SUPPORTED_VERSION = 9
MAX_BACKUP_SIZE = 512 * 1024 * 1024


def prepare_restore(path, recovery_code):

    path = Path(path)

    if path.is_symlink() or not path.is_file():
        raise ValueError("Nieprawidlowy plik kopii.")

    key = recover_backup_key(recovery_code)

    with path.open("rb") as stream:
        content = stream.read(MAX_BACKUP_SIZE + 1)

    if not content or len(content) > MAX_BACKUP_SIZE:
        raise ValueError("Nieprawidlowy rozmiar kopii.")

    snapshot = decrypt_backup(content, key)

    validate_snapshot(snapshot)

    with closing(sqlite3.connect(":memory:")) as conn:

        conn.deserialize(snapshot)
        conn.execute("PRAGMA trusted_schema = OFF")
        conn.execute("PRAGMA query_only = ON")

        version = conn.execute(
            "PRAGMA user_version"
        ).fetchone()[0]

        if version != SUPPORTED_VERSION:
            raise ValueError(
                "Niezgodna wersja bazy danych."
            )

        validate_schema(conn)

    return snapshot

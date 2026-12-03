import os
import sqlite3
import tempfile

from pathlib import Path
from contextlib import closing

from modules.backup_validation import validate_snapshot
from modules.backup_schema import validate_schema
from modules.backup_storage import save_backup
from modules.backup_key_protection import validate_backup_key
from modules.storage_security import secure_directory
from modules.safe_file import protect_file, publish_file


def validate_database(snapshot):

    validate_snapshot(snapshot)

    with closing(sqlite3.connect(":memory:")) as conn:

        conn.deserialize(snapshot)
        conn.execute("PRAGMA trusted_schema = OFF")
        conn.execute("PRAGMA query_only = ON")

        if conn.execute(
            "PRAGMA user_version"
        ).fetchone()[0] != 9:
            raise ValueError("Niezgodna wersja bazy.")

        validate_schema(conn)


def replace_database(snapshot, database, directory, key, lock):

    validate_backup_key(key)

    if not lock.is_locked():
        raise RuntimeError("Brak blokady aplikacji.")

    database = Path(database)

    if database.parent.resolve() != Path(
        lock.lock.fileName()
    ).parent.resolve():
        raise RuntimeError("Niezgodna blokada aplikacji.")

    secure_directory(database.parent)

    validate_database(snapshot)

    existing = os.path.lexists(database)

    if existing:

        if database.is_symlink() or not database.is_file():
            raise ValueError("Nieprawidlowa baza danych.")

        info = database.stat()

        if info.st_nlink != 1:
            raise ValueError("Nieprawidlowe dowiazanie bazy.")

        if getattr(info, "st_file_attributes", 0) & 0x400:
            raise ValueError("Nieprawidlowy plik bazy.")

    for suffix in ("-journal", "-wal", "-shm"):

        if os.path.lexists(str(database) + suffix):
            raise RuntimeError("Baza wymaga zamkniecia.")

    safety_copy = None

    if existing:

        if os.name == "nt":
            from modules.windows_storage_security import (
                verify_windows_path
            )

            verify_windows_path(database, directory=False)

        previous = database.read_bytes()
        validate_database(previous)

        safety_directory = secure_directory(
            secure_directory(Path(directory)) / "before_restore"
        )

        safety_copy = save_backup(
            previous, key, safety_directory
        )

    temporary = None

    try:

        with tempfile.NamedTemporaryFile(
            mode="wb",
            dir=database.parent,
            prefix=".restore_",
            suffix=".tmp",
            delete=False
        ) as stream:

            temporary = Path(stream.name)

            protect_file(stream)
            stream.write(snapshot)
            stream.flush()
            os.fsync(stream.fileno())

        if os.name == "nt":
            from modules.windows_storage_security import (
                verify_windows_path
            )

            verify_windows_path(temporary, directory=False)

        else:
            import stat

            info = temporary.lstat()

            if not stat.S_ISREG(info.st_mode):
                raise PermissionError("Nieprawidlowy plik.")

            if stat.S_IMODE(info.st_mode) != 0o600:
                raise PermissionError("Nieprawidlowe uprawnienia.")

            if info.st_uid != os.getuid() or info.st_nlink != 1:
                raise PermissionError("Nieprawidlowy wlasciciel lub dowiazanie.")

        validate_database(temporary.read_bytes())

        for suffix in ("-journal", "-wal", "-shm"):

            if os.path.lexists(str(database) + suffix):
                raise RuntimeError("Baza jest zajeta.")

        if existing:
            os.replace(temporary, database)
        else:
            publish_file(temporary, database)

        return safety_copy

    finally:

        if temporary is not None:
            temporary.unlink(missing_ok=True)

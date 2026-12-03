import os
import tempfile

from pathlib import Path

from modules.backup_key_protection import (
    validate_backup_key,
    protect_backup_key,
    unprotect_backup_key
)

from modules.storage_security import secure_directory
from modules.safe_file import protect_file, publish_file


from modules.backup_lock import backup_lock
from modules.backup_recovery import recover_backup_key

KEY_FILENAME = "backup_key.dpapi"


def load_backup_key(directory):

    path = Path(directory) / KEY_FILENAME

    if path.is_symlink() or not path.is_file():
        raise ValueError("Brak poprawnego pliku klucza.")

    with path.open("rb") as stream:
        content = stream.read(65537)

    if not content or len(content) > 65536:
        raise ValueError("Nieprawidlowy plik klucza.")

    return unprotect_backup_key(content)


def initialize_backup_key(directory, key, confirmation):

    validate_backup_key(key)

    if recover_backup_key(confirmation) != key:
        raise ValueError(
            "Kod odzyskiwania jest niezgodny."
        )

    with backup_lock(directory):
        return _initialize_backup_key(directory, key)


def recover_backup_key_store(directory, backup_path, code):

    from modules.backup_restore import prepare_restore

    with backup_lock(directory):

        directory = secure_directory(Path(directory))

        if os.path.lexists(directory / KEY_FILENAME):
            raise FileExistsError("Klucz juz istnieje.")

        snapshot = prepare_restore(backup_path, code)
        key = recover_backup_key(code)

        try:
            return _initialize_backup_key(
                directory, key, recovered=True
            )
        finally:
            snapshot = None
            key = None


def _initialize_backup_key(directory, key, recovered=False):

    directory = secure_directory(Path(directory))
    destination = directory / KEY_FILENAME

    if os.path.lexists(destination):
        raise FileExistsError("Klucz juz istnieje.")

    if not recovered and any(directory.glob("*.hab")):
        raise ValueError(
            "Istnieja kopie zapasowe. "
            "Wymagany jest kod odzyskiwania."
        )

    content = protect_backup_key(key)

    temporary = None

    try:

        with tempfile.NamedTemporaryFile(
            mode="wb",
            dir=directory,
            prefix=".key_",
            suffix=".tmp",
            delete=False
        ) as stream:

            temporary = Path(stream.name)

            protect_file(stream)
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())

        if unprotect_backup_key(
            temporary.read_bytes()
        ) != key:
            raise ValueError("Blad weryfikacji klucza.")

        publish_file(temporary, destination)

        return key

    finally:

        if temporary is not None:
            temporary.unlink(missing_ok=True)

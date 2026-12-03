import os
import tempfile
from pathlib import Path
from shutil import copyfileobj
from hashlib import sha256

from modules.backup_lock import backup_lock
from modules.backup_key_store import load_backup_key
from modules.backup_rotation import valid_backups
from modules.safe_file import protect_file, publish_file


def file_hash(path):
    digest = sha256()

    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)

    return digest.digest()


def export_backup(directory, destination):
    directory = Path(directory).resolve()
    destination = Path(destination).resolve()

    if not destination.is_dir():
        raise ValueError("Nieprawidlowy katalog.")

    if destination == directory or directory in destination.parents:
        raise ValueError("Wybierz katalog poza magazynem kopii.")

    with backup_lock(directory):
        key = load_backup_key(directory)
        copies = valid_backups(directory, key)

        if not copies:
            raise ValueError("Brak poprawnej kopii zapasowej.")

        source = copies[0][1]
        target = destination / source.name
        temporary = None

        if os.path.lexists(target):
            raise FileExistsError("Kopia juz istnieje.")

        try:
            with tempfile.NamedTemporaryFile(
                mode="wb",
                dir=destination,
                prefix=".ha_export_",
                suffix=".tmp",
                delete=False
            ) as stream:

                temporary = Path(stream.name)
                protect_file(stream)

                with source.open("rb") as original:
                    copyfileobj(original, stream)

                stream.flush()
                os.fsync(stream.fileno())

            if file_hash(source) != file_hash(temporary):
                raise ValueError("Blad weryfikacji kopii.")

            publish_file(temporary, target)
            return target

        finally:
            if temporary is not None:
                temporary.unlink(missing_ok=True)

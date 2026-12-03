from pathlib import Path
from contextlib import contextmanager

from PySide6.QtCore import QLockFile

from modules.storage_security import secure_directory


class BackupBusyError(RuntimeError):
    pass


@contextmanager
def backup_lock(directory):

    directory = secure_directory(Path(directory))

    lock = QLockFile(
        str(directory / ".backup.lock")
    )

    lock.setStaleLockTime(0)

    if not lock.tryLock(0):

        if lock.error() == QLockFile.LockError.LockFailedError:
            raise BackupBusyError(
                "Trwa wykonywanie kopii zapasowej."
            )

        raise OSError(
            "Nie udalo sie zabezpieczyc operacji kopii."
        )

    try:
        yield

    finally:
        lock.unlock()

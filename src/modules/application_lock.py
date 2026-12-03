from pathlib import Path

from PySide6.QtCore import QLockFile

from modules.storage_security import secure_directory


class ApplicationLock:

    def __init__(self, directory):

        directory = secure_directory(Path(directory))

        self.lock = QLockFile(
            str(directory / ".application.lock")
        )

        self.lock.setStaleLockTime(0)

    def acquire(self):

        if self.lock.isLocked():
            return True

        return self.lock.tryLock(0)

    def release(self):

        if self.lock.isLocked():
            self.lock.unlock()

    def is_locked(self):

        return self.lock.isLocked()

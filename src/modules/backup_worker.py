from pathlib import Path

from PySide6.QtCore import QThread, Signal

from modules.backup_service import run_backup
from modules.backup_lock import BackupBusyError


class BackupWorker(QThread):

    completed = Signal(object)
    failed = Signal(str)
    skipped = Signal()

    def __init__(self, directory, force=False, parent=None):

        super().__init__(parent)

        self.directory = Path(directory)
        self.force = force

    def run(self):

        try:

            result = run_backup(
                self.directory,
                force=self.force
            )

            if result is None:
                self.skipped.emit()
            else:
                self.completed.emit(result)

        except BackupBusyError:
            self.skipped.emit()

        except Exception:
            self.failed.emit(
                "Nie udalo sie wykonac kopii zapasowej."
            )

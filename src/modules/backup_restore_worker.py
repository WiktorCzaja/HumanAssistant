from PySide6.QtCore import QThread, Signal

from modules.backup_restore import prepare_restore
from modules.backup_recovery import recover_backup_key


class BackupRestoreWorker(QThread):

    verified = Signal(object)
    failed = Signal()

    def __init__(self, path, code, parent=None):

        super().__init__(parent)

        self.path = path
        self.code = code

    def run(self):

        try:
            snapshot = prepare_restore(
                self.path, self.code
            )

            self.verified.emit((
                snapshot,
                recover_backup_key(self.code)
            ))

        except Exception:
            self.failed.emit()

        finally:
            self.code = None
            self.path = None

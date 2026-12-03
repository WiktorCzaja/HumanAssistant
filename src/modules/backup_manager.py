import os
from pathlib import Path

from PySide6.QtCore import QObject, QTimer, Signal, Slot, QSettings

from modules.backup_worker import BackupWorker
from modules.backup_key_store import KEY_FILENAME


class BackupManager(QObject):

    completed = Signal(object)
    failed = Signal(str)

    def __init__(self, directory, parent=None):

        super().__init__(parent)

        self.directory = Path(directory)
        self.worker = None
        self.running = False

        self.timer = QTimer(self)
        self.timer.setInterval(900000)
        self.timer.timeout.connect(self.check_backup)

        self.initial_timer = QTimer(self)
        self.initial_timer.setSingleShot(True)
        self.initial_timer.setInterval(10000)
        self.initial_timer.timeout.connect(self.check_backup)

    def start(self):

        if self.running:
            return

        self.running = True
        self.timer.start()
        self.initial_timer.start()

    @Slot()
    def check_backup(self):

        if self.running:
            self.request_backup()

    def request_backup(self, force=False):

        if not self.running or self.worker is not None:
            return False

        if not os.path.lexists(self.directory / KEY_FILENAME):
            return False

        self.worker = BackupWorker(
            self.directory,
            force=force,
            parent=self
        )

        self.worker.completed.connect(self.record_completion)
        self.worker.failed.connect(self.failed.emit)
        self.worker.finished.connect(self.worker_finished)

        self.worker.start()

        return True

    @Slot(object)
    def record_completion(self, result):
        from datetime import datetime

        store = QSettings("HumanAssistant", "HumanAssistant")
        store.setValue(
            "backup/last_success",
            datetime.now().astimezone().isoformat()
        )
        store.sync()

        if store.status() != QSettings.Status.NoError:
            self.failed.emit(
                "Kopia wykonana, ale nie zapisano daty."
            )

        self.completed.emit(result)

    @Slot()
    def worker_finished(self):

        if self.worker is not None:
            self.worker.wait()
            self.worker.deleteLater()
            self.worker = None

    def stop(self):

        self.running = False
        self.timer.stop()
        self.initial_timer.stop()

        if self.worker is not None:

            self.worker.wait()

            try:
                self.worker.finished.disconnect(
                    self.worker_finished
                )
            except (RuntimeError, TypeError):
                pass

            self.worker.deleteLater()
            self.worker = None

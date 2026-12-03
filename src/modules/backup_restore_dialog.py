from pathlib import Path

from PySide6.QtWidgets import (
    QDialog,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QFileDialog,
    QMessageBox
)

from modules.backup_recovery import recover_backup_key
from modules.backup_restore_worker import BackupRestoreWorker


class BackupRestoreDialog(QDialog):

    def __init__(self, directory, parent=None):

        super().__init__(parent)

        self.directory = Path(directory)
        self.selected_file = None
        self.snapshot = None
        self.recovered_key = None
        self.worker = None
        self.verification_failed = False

        self.setWindowTitle("Przywracanie danych")
        self.setMinimumSize(320, 240)
        self.resize(720, 650)

        from PySide6.QtWidgets import QScrollArea, QWidget
        from PySide6.QtCore import QTimer
        from modules.window_manager import fit_window
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea(self)
        scroll.setWidgetResizable(True)
        content = QWidget()
        layout = QVBoxLayout(content)
        scroll.setWidget(content)
        outer.addWidget(scroll)
        QTimer.singleShot(0, self, lambda: fit_window(self))
        layout.setSpacing(16)

        title = QLabel("Przywracanie danych z kopii")
        title.setStyleSheet(
            "font-size: 24px; font-weight: bold;"
        )
        layout.addWidget(title)

        warning = QLabel(
            "Przywrócenie kopii zastąpi obecne dane. "
            "Dotychczasowa baza zostanie wcześniej "
            "zabezpieczona. Operacja będzie wymagała "
            "ponownego uruchomienia programu."
        )
        warning.setWordWrap(True)
        layout.addWidget(warning)

        self.file_label = QLabel("Nie wybrano kopii.")
        self.file_label.setWordWrap(True)
        layout.addWidget(self.file_label)

        self.choose = choose = QPushButton("Wybierz kopię zapasową")
        choose.clicked.connect(self.choose_file)
        layout.addWidget(choose)

        layout.addWidget(
            QLabel("Kod odzyskiwania kopii:")
        )

        self.code = QLineEdit()
        self.code.setMaxLength(128)
        self.code.setEchoMode(
            QLineEdit.EchoMode.Password
        )
        self.code.textChanged.connect(self.refresh)
        layout.addWidget(self.code)

        self.restore_button = QPushButton("Kontynuuj")
        self.restore_button.setEnabled(False)
        self.restore_button.clicked.connect(self.confirm)
        layout.addWidget(self.restore_button)

        self.cancel = cancel = QPushButton("Anuluj")
        cancel.clicked.connect(self.reject)
        layout.addWidget(cancel)

        self.rejected.connect(self.clear_sensitive)

    def choose_file(self):

        filename, _ = QFileDialog.getOpenFileName(
            self,
            "Wybierz kopię zapasową",
            str(self.directory),
            "Kopie Human Assistant (*.hab)"
        )

        if filename:
            self.set_file(filename)

    def set_file(self, filename):

        self.selected_file = Path(filename)
        self.file_label.setText(
            self.selected_file.name
        )
        self.refresh()

    def refresh(self, *args):

        valid = False

        try:
            recover_backup_key(self.code.text())

            valid = (
                self.selected_file is not None
                and self.selected_file.is_file()
                and not self.selected_file.is_symlink()
                and self.selected_file.suffix.lower() == ".hab"
            )

        except ValueError:
            pass

        self.restore_button.setEnabled(
            valid and self.worker is None
        )

    def confirm(self):

        self.refresh()

        if not self.restore_button.isEnabled():
            return

        answer = QMessageBox.question(
            self,
            "Przywracanie danych",
            "Czy na pewno chcesz kontynuować "
            "przywracanie danych?",
            QMessageBox.StandardButton.Yes
            | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )

        if answer != QMessageBox.StandardButton.Yes:
            return

        if self.worker is not None:
            return

        self.snapshot = None
        self.verification_failed = False

        self.worker = BackupRestoreWorker(
            self.selected_file,
            self.code.text(),
            self
        )

        self.worker.verified.connect(
            self.verification_completed
        )

        self.worker.failed.connect(
            self.verification_error
        )

        self.worker.finished.connect(
            self.verification_finished
        )

        self.code.clear()
        self.code.setEnabled(False)
        self.choose.setEnabled(False)
        self.cancel.setEnabled(False)
        self.restore_button.setEnabled(False)
        self.restore_button.setText("Sprawdzanie kopii...")

        self.worker.start()

    def verification_completed(self, result):

        self.snapshot, self.recovered_key = result

    def verification_error(self):

        self.verification_failed = True

    def verification_finished(self):

        self.worker.wait()
        self.worker.deleteLater()
        self.worker = None

        self.code.setEnabled(True)
        self.choose.setEnabled(True)
        self.cancel.setEnabled(True)
        self.restore_button.setText("Kontynuuj")

        if self.verification_failed or self.snapshot is None:

            self.snapshot = None

            QMessageBox.warning(
                self,
                "Przywracanie danych",
                "Nie udało się zweryfikować kopii. "
                "Sprawdź plik oraz kod odzyskiwania."
            )

            self.refresh()
            return

        self.accept()

    def reject(self):

        if self.worker is None:
            super().reject()

    def closeEvent(self, event):

        if self.worker is not None:
            event.ignore()
            return

        super().closeEvent(event)

    def take_snapshot(self):

        result = (self.snapshot, self.recovered_key)
        self.clear_sensitive()
        return result

    def clear_sensitive(self):

        self.snapshot = None
        self.recovered_key = None
        self.code.clear()
        self.selected_file = None
        self.file_label.setText("Nie wybrano kopii.")
        self.restore_button.setEnabled(False)

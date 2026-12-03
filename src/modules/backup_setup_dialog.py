from pathlib import Path

from PySide6.QtWidgets import (
    QDialog,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QHBoxLayout,
    QMessageBox
)

from modules.backup_key_protection import generate_backup_key
from modules.backup_recovery import (
    create_recovery_code,
    recover_backup_key
)
from modules.backup_key_store import initialize_backup_key


class BackupSetupDialog(QDialog):

    def __init__(self, directory, parent=None):

        super().__init__(parent)

        self.directory = Path(directory)
        self.key = generate_backup_key()

        self.setWindowTitle("Kopie zapasowe")
        self.setMinimumSize(320, 240)
        self.resize(760, 650)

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

        title = QLabel("Automatyczne kopie zapasowe")
        title.setStyleSheet(
            "font-size: 24px; font-weight: bold;"
        )
        layout.addWidget(title)

        description = QLabel(
            "Program będzie automatycznie tworzył "
            "zaszyfrowane kopie Twoich danych."
        )
        description.setWordWrap(True)
        layout.addWidget(description)

        warning = QLabel(
            "Zapisz poniższy kod w bezpiecznym miejscu, "
            "poza tym komputerem. Będzie potrzebny "
            "do odzyskania kopii po awarii lub "
            "ponownej instalacji systemu. "
            "Nie udostępniaj go innym osobom."
        )
        warning.setWordWrap(True)
        layout.addWidget(warning)

        self.code = QLineEdit(
            create_recovery_code(self.key)
        )
        self.code.setReadOnly(True)
        self.code.setStyleSheet(
            "font-family: monospace; font-size: 14px;"
        )
        layout.addWidget(self.code)

        layout.addWidget(
            QLabel("Wpisz zapisany kod odzyskiwania:")
        )

        self.confirmation = QLineEdit()
        self.confirmation.setMaxLength(128)
        self.confirmation.setEchoMode(
            QLineEdit.EchoMode.Password
        )
        layout.addWidget(self.confirmation)

        buttons = QHBoxLayout()

        self.activate_button = QPushButton(
            "Włącz automatyczne kopie"
        )
        self.activate_button.setEnabled(False)
        self.activate_button.clicked.connect(self.activate)

        cancel = QPushButton("Anuluj")
        cancel.clicked.connect(self.reject)

        buttons.addWidget(self.activate_button)
        buttons.addWidget(cancel)

        layout.addLayout(buttons)

        self.confirmation.textChanged.connect(
            self.check_confirmation
        )

        self.finished.connect(self.clear_sensitive)

    def check_confirmation(self, text):

        try:
            valid = (
                self.key is not None
                and recover_backup_key(text) == self.key
            )
        except ValueError:
            valid = False

        self.activate_button.setEnabled(valid)

    def activate(self):

        if self.key is None:
            return

        try:
            initialize_backup_key(
                self.directory,
                self.key,
                self.confirmation.text()
            )

        except Exception:

            QMessageBox.warning(
                self,
                "Kopie zapasowe",
                "Nie udało się aktywować kopii zapasowych."
            )
            return

        self.accept()

    def clear_sensitive(self, result=0):

        self.key = None
        self.code.clear()
        self.confirmation.clear()
        self.activate_button.setEnabled(False)

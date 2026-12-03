
from PySide6.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QCheckBox,
    QPushButton,
    QMessageBox
)

from modules.document_repository import get_vault_settings
from modules.document_vault import unlock_vault


class DocumentVaultUnlockDialog(QDialog):

    def __init__(self, parent=None):

        super().__init__(parent)

        self.master_key = None
        self.recovery_requested = False

        self.setWindowTitle("Odblokuj sejf dokumentów")
        self.resize(650, 450)

        from PySide6.QtWidgets import QScrollArea, QWidget
        from PySide6.QtCore import QTimer
        from modules.window_manager import fit_window
        self.setMinimumSize(320, 240)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea(self)
        scroll.setWidgetResizable(True)
        body = QWidget()
        scroll.setWidget(body)
        outer.addWidget(scroll)
        layout = QVBoxLayout(body)
        QTimer.singleShot(0, self, lambda: fit_window(self))
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(14)

        title = QLabel("Sejf dokumentów")
        title.setObjectName("title")
        layout.addWidget(title)

        info = QLabel(
            "Wprowadź hasło, aby uzyskać dostęp "
            "do zaszyfrowanych dokumentów."
        )
        info.setWordWrap(True)
        layout.addWidget(info)

        layout.addWidget(QLabel("Hasło do sejfu"))

        self.password_input = QLineEdit()
        self.password_input.setEchoMode(
            QLineEdit.EchoMode.Password
        )
        self.password_input.setMinimumHeight(45)
        self.password_input.setPlaceholderText(
            "Wprowadź hasło"
        )

        layout.addWidget(self.password_input)

        self.show_password = QCheckBox("Pokaż hasło")

        self.show_password.toggled.connect(
            self.toggle_password
        )

        layout.addWidget(self.show_password)

        self.status_label = QLabel(
            "Sejf jest zablokowany."
        )
        self.status_label.setWordWrap(True)
        layout.addWidget(self.status_label)

        layout.addStretch()

        self.unlock_button = QPushButton("Odblokuj sejf")
        self.unlock_button.setMinimumHeight(55)
        self.unlock_button.clicked.connect(
            self.unlock
        )
        self.unlock_button.setDefault(True)

        layout.addWidget(self.unlock_button)

        buttons = QHBoxLayout()

        self.recovery_button = QPushButton(
            "Nie pamiętam hasła"
        )
        self.recovery_button.setMinimumHeight(55)
        self.recovery_button.clicked.connect(
            self.request_recovery
        )

        cancel_button = QPushButton("Anuluj")
        cancel_button.setMinimumHeight(55)
        cancel_button.clicked.connect(self.reject)

        buttons.addWidget(self.recovery_button)
        buttons.addWidget(cancel_button)

        layout.addLayout(buttons)

        self.finished.connect(self.clear_password)
        self.password_input.setFocus()


    def toggle_password(self, checked):

        self.password_input.setEchoMode(
            QLineEdit.EchoMode.Normal
            if checked
            else QLineEdit.EchoMode.Password
        )


    def clear_password(self, *args):

        self.password_input.clear()
        self.show_password.setChecked(False)


    def request_recovery(self):

        self.recovery_requested = True
        self.master_key = None

        self.clear_password()
        self.reject()


    def unlock(self):

        password = self.password_input.text()

        if not password:

            self.status_label.setText(
                "Wprowadź hasło do sejfu."
            )
            self.password_input.setFocus()
            return

        self.unlock_button.setEnabled(False)
        self.recovery_button.setEnabled(False)

        self.master_key = None

        try:

            settings = get_vault_settings()

            if settings is None:

                self.status_label.setText(
                    "Sejf dokumentów nie istnieje."
                )
                return

            self.master_key = unlock_vault(
                password,
                settings
            )

            self.clear_password()
            self.accept()

        except Exception:

            self.master_key = None

            self.status_label.setText(
                "Nie udało się odblokować sejfu. "
                "Sprawdź hasło i spróbuj ponownie."
            )

            self.status_label.setStyleSheet(
                "color: #a52532;"
            )

            self.clear_password()
            self.password_input.setFocus()

        finally:

            self.unlock_button.setEnabled(True)
            self.recovery_button.setEnabled(True)

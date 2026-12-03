
from PySide6.QtCore import Qt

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

from modules.document_security_config import (
    MIN_PASSWORD_LENGTH
)

from modules.document_vault import (
    validate_password,
    create_vault
)

from modules.document_repository import (
    save_vault_settings,
    vault_exists
)


class DocumentVaultSetupDialog(QDialog):

    def __init__(self, parent=None):

        super().__init__(parent)

        self.master_key = None

        self.setWindowTitle("Utwórz sejf dokumentów")
        self.resize(750, 650)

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
            "Dokumenty będą przechowywane lokalnie "
            "w postaci zaszyfrowanej.\n\n"
            "Ustaw hasło zabezpieczające dostęp do sejfu."
        )
        info.setWordWrap(True)
        layout.addWidget(info)

        layout.addWidget(QLabel(
            f"Hasło (minimum {MIN_PASSWORD_LENGTH} znaków)"
        ))

        self.password_input = QLineEdit()
        self.password_input.setEchoMode(
            QLineEdit.EchoMode.Password
        )
        self.password_input.setMinimumHeight(45)
        layout.addWidget(self.password_input)

        layout.addWidget(QLabel("Powtórz hasło"))

        self.confirm_input = QLineEdit()
        self.confirm_input.setEchoMode(
            QLineEdit.EchoMode.Password
        )
        self.confirm_input.setMinimumHeight(45)
        layout.addWidget(self.confirm_input)

        self.show_password = QCheckBox("Pokaż hasło")
        self.show_password.toggled.connect(
            self.toggle_password
        )
        layout.addWidget(self.show_password)

        warning = QLabel(
            "Jeżeli utracisz hasło oraz kod odzyskiwania, "
            "odzyskanie dokumentów nie będzie możliwe."
        )
        warning.setWordWrap(True)
        warning.setStyleSheet(
            "color: #a52532; font-weight: bold;"
        )
        layout.addWidget(warning)

        layout.addStretch()

        buttons = QHBoxLayout()

        self.create_button = QPushButton("Utwórz sejf")
        self.create_button.setMinimumHeight(55)
        self.create_button.clicked.connect(
            self.setup_vault
        )

        cancel_button = QPushButton("Anuluj")
        cancel_button.setMinimumHeight(55)
        cancel_button.clicked.connect(self.reject)

        buttons.addWidget(self.create_button)
        buttons.addWidget(cancel_button)

        layout.addLayout(buttons)

        self.finished.connect(self.clear_passwords)


    def toggle_password(self, checked):

        mode = (
            QLineEdit.EchoMode.Normal
            if checked
            else QLineEdit.EchoMode.Password
        )

        self.password_input.setEchoMode(mode)
        self.confirm_input.setEchoMode(mode)


    def clear_passwords(self, *args):

        self.password_input.clear()
        self.confirm_input.clear()


    def confirm_recovery(self, recovery_code):

        dialog = QDialog(self)
        dialog.setWindowTitle("Kod odzyskiwania")
        dialog.resize(750, 450)

        from PySide6.QtWidgets import QScrollArea, QWidget
        from PySide6.QtCore import QTimer
        from modules.window_manager import fit_window
        dialog.setMinimumSize(320, 240)
        outer = QVBoxLayout(dialog)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea(dialog)
        scroll.setWidgetResizable(True)
        body = QWidget()
        scroll.setWidget(body)
        outer.addWidget(scroll)
        layout = QVBoxLayout(body)
        QTimer.singleShot(0, dialog, lambda: fit_window(dialog))
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(14)

        title = QLabel("Kod odzyskiwania")
        title.setObjectName("title")
        layout.addWidget(title)

        info = QLabel(
            "Zapisz poniższy kod i przechowuj go "
            "w bezpiecznym miejscu.\n\n"
            "Kod umożliwia odzyskanie dostępu do sejfu "
            "bez znajomości hasła."
        )
        info.setWordWrap(True)
        layout.addWidget(info)

        groups = recovery_code.split("-")

        code = QLabel(
            "-".join(groups[:4])
            + "\n"
            + "-".join(groups[4:])
        )

        code.setAlignment(Qt.AlignmentFlag.AlignCenter)
        code.setStyleSheet(
            "font-family: monospace;"
            "font-size: 22px;"
            "font-weight: bold;"
            "background: white;"
            "padding: 20px;"
            "border: 2px solid #b8d0c8;"
            "border-radius: 8px;"
        )

        layout.addWidget(code)

        confirmation = QCheckBox(
            "Zapisałem kod odzyskiwania "
            "w bezpiecznym miejscu."
        )
        layout.addWidget(confirmation)

        layout.addStretch()

        buttons = QHBoxLayout()

        accept_button = QPushButton("Zatwierdź")
        accept_button.setMinimumHeight(55)
        accept_button.setEnabled(False)

        confirmation.toggled.connect(
            accept_button.setEnabled
        )

        accept_button.clicked.connect(dialog.accept)

        cancel_button = QPushButton("Anuluj")
        cancel_button.setMinimumHeight(55)
        cancel_button.clicked.connect(dialog.reject)

        buttons.addWidget(accept_button)
        buttons.addWidget(cancel_button)

        layout.addLayout(buttons)

        try:

            return (
                dialog.exec()
                == QDialog.DialogCode.Accepted
            )

        finally:

            code.clear()
            dialog.deleteLater()


    def setup_vault(self):

        password = self.password_input.text()
        confirmation = self.confirm_input.text()

        self.create_button.setEnabled(False)

        try:

            if vault_exists():
                raise ValueError("Sejf już istnieje.")

            validate_password(password)

            if password != confirmation:
                raise ValueError("Hasła nie są identyczne.")

            settings, master_key, recovery_code = (
                create_vault(password)
            )

            if not self.confirm_recovery(recovery_code):
                return

            save_vault_settings(settings)

            self.master_key = master_key

            self.clear_passwords()
            self.accept()

        except ValueError as error:

            QMessageBox.warning(
                self,
                "Nie można utworzyć sejfu",
                str(error)
            )

        except Exception:

            QMessageBox.warning(
                self,
                "Błąd",
                "Nie udało się utworzyć sejfu dokumentów."
            )

        finally:

            self.create_button.setEnabled(True)

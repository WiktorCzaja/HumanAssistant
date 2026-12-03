
from PySide6.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QCheckBox,
    QPushButton
)

from modules.document_security_config import (
    MIN_PASSWORD_LENGTH
)

from modules.document_vault import (
    validate_password,
    recover_vault,
    rewrap_password
)

from modules.document_repository import (
    get_vault_settings,
    update_vault_settings
)


class DocumentVaultRecoveryDialog(QDialog):

    def __init__(self, parent=None):

        super().__init__(parent)

        self.master_key = None

        self.setWindowTitle("Odzyskiwanie dostępu do sejfu")
        self.resize(800, 650)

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

        title = QLabel("Odzyskiwanie dostępu")
        title.setObjectName("title")
        layout.addWidget(title)

        info = QLabel(
            "Wprowadź kod odzyskiwania otrzymany "
            "podczas tworzenia sejfu.\n\n"
            "Ustawienie nowego hasła nie spowoduje "
            "usunięcia zapisanych dokumentów."
        )
        info.setWordWrap(True)
        layout.addWidget(info)

        layout.addWidget(QLabel("Kod odzyskiwania"))

        self.recovery_input = QLineEdit()
        self.recovery_input.setEchoMode(
            QLineEdit.EchoMode.Password
        )
        self.recovery_input.setMinimumHeight(45)
        self.recovery_input.setMaxLength(256)
        self.recovery_input.setPlaceholderText(
            "Wprowadź kod odzyskiwania"
        )
        layout.addWidget(self.recovery_input)

        layout.addWidget(QLabel(
            f"Nowe hasło (minimum {MIN_PASSWORD_LENGTH} znaków)"
        ))

        self.password_input = QLineEdit()
        self.password_input.setEchoMode(
            QLineEdit.EchoMode.Password
        )
        self.password_input.setMinimumHeight(45)
        layout.addWidget(self.password_input)

        layout.addWidget(QLabel("Powtórz nowe hasło"))

        self.confirm_input = QLineEdit()
        self.confirm_input.setEchoMode(
            QLineEdit.EchoMode.Password
        )
        self.confirm_input.setMinimumHeight(45)
        layout.addWidget(self.confirm_input)

        self.show_password = QCheckBox(
            "Pokaż kod odzyskiwania i hasło"
        )
        self.show_password.toggled.connect(
            self.toggle_password
        )
        layout.addWidget(self.show_password)

        self.status_label = QLabel(
            "Wprowadź kod odzyskiwania i nowe hasło."
        )
        self.status_label.setWordWrap(True)
        layout.addWidget(self.status_label)

        layout.addStretch()

        buttons = QHBoxLayout()

        self.recover_button = QPushButton(
            "Odzyskaj dostęp"
        )
        self.recover_button.setMinimumHeight(55)
        self.recover_button.clicked.connect(
            self.recover
        )

        cancel_button = QPushButton("Anuluj")
        cancel_button.setMinimumHeight(55)
        cancel_button.clicked.connect(self.reject)

        buttons.addWidget(self.recover_button)
        buttons.addWidget(cancel_button)

        layout.addLayout(buttons)

        self.finished.connect(self.clear_fields)
        self.recovery_input.setFocus()


    def toggle_password(self, checked):

        mode = (
            QLineEdit.EchoMode.Normal
            if checked
            else QLineEdit.EchoMode.Password
        )

        for field in (
            self.recovery_input,
            self.password_input,
            self.confirm_input
        ):
            field.setEchoMode(mode)


    def clear_fields(self, *args):

        self.recovery_input.clear()
        self.password_input.clear()
        self.confirm_input.clear()
        self.show_password.setChecked(False)


    def show_error(self, message):

        self.status_label.setText(message)
        self.status_label.setStyleSheet(
            "color: #a52532;"
        )


    def recover(self):

        self.master_key = None

        recovery_code = self.recovery_input.text().strip()
        password = self.password_input.text()
        confirmation = self.confirm_input.text()

        if not recovery_code:

            self.show_error(
                "Wprowadź kod odzyskiwania."
            )
            return

        try:

            validate_password(password)

        except ValueError as error:

            self.show_error(str(error))
            return

        if password != confirmation:

            self.show_error(
                "Hasła nie są identyczne."
            )
            return

        self.recover_button.setEnabled(False)

        try:

            settings = get_vault_settings()

            if settings is None:

                self.show_error(
                    "Sejf dokumentów nie istnieje."
                )
                return

            try:

                master_key = recover_vault(
                    recovery_code,
                    settings
                )

            except Exception:

                self.show_error(
                    "Nie udało się odzyskać dostępu. "
                    "Sprawdź kod odzyskiwania."
                )

                self.recovery_input.clear()
                self.recovery_input.setFocus()
                return

            updated = rewrap_password(
                master_key,
                password,
                settings
            )

            update_vault_settings(
                settings,
                updated
            )

            self.master_key = master_key

            self.clear_fields()
            self.accept()

        except Exception:

            self.master_key = None

            self.show_error(
                "Nie udało się zapisać nowego hasła."
            )

        finally:

            self.recover_button.setEnabled(True)

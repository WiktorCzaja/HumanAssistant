from PySide6.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton
)

from modules.document_repository import (
    get_vault_settings,
    update_vault_settings
)

from modules.document_vault import (
    unlock_vault,
    rewrap_password,
    validate_password
)

from modules.document_security_config import (
    MIN_PASSWORD_LENGTH
)


class DocumentVaultPasswordDialog(QDialog):

    def __init__(self, session, parent=None):

        super().__init__(parent)

        self.session = session

        self.setWindowTitle("Zmiana hasła do sejfu")
        self.resize(650, 500)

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
        layout.setSpacing(12)

        title = QLabel("Zmień hasło do sejfu")
        title.setObjectName("title")
        layout.addWidget(title)

        self.old_password = QLineEdit()
        self.new_password = QLineEdit()
        self.confirm_password = QLineEdit()

        for label, field in (
            ("Dotychczasowe hasło", self.old_password),
            ("Nowe hasło", self.new_password),
            ("Powtórz nowe hasło", self.confirm_password)
        ):

            layout.addWidget(QLabel(label))

            field.setEchoMode(
                QLineEdit.EchoMode.Password
            )

            field.setMinimumHeight(45)

            layout.addWidget(field)

        info = QLabel(
            f"Minimalna długość hasła: "
            f"{MIN_PASSWORD_LENGTH} znaków. "
            "Klucz odzyskiwania pozostanie bez zmian. "
            "Starsze kopie sejfu mogą nadal wymagać "
            "poprzedniego hasła."
        )

        info.setWordWrap(True)
        layout.addWidget(info)

        self.status_label = QLabel("")
        self.status_label.setWordWrap(True)
        layout.addWidget(self.status_label)

        layout.addStretch()

        buttons = QHBoxLayout()

        self.save_button = QPushButton("Zmień hasło")
        cancel = QPushButton("Anuluj")

        self.save_button.setMinimumHeight(55)
        cancel.setMinimumHeight(55)

        buttons.addWidget(self.save_button)
        buttons.addWidget(cancel)

        layout.addLayout(buttons)

        self.save_button.clicked.connect(
            self.save_password
        )

        cancel.clicked.connect(self.reject)

        self.session.locked.connect(self.on_locked)
        self.finished.connect(self.cleanup)


    def save_password(self):

        self.save_button.setEnabled(False)

        try:

            active_key = self.session.get_master_key()

            old = self.old_password.text()
            new = self.new_password.text()
            confirm = self.confirm_password.text()

            if new != confirm:

                self.status_label.setText(
                    "Nowe hasła nie są identyczne."
                )

                return

            if old == new:

                self.status_label.setText(
                    "Nowe hasło musi być inne."
                )

                return

            validate_password(new)

            previous = get_vault_settings()

            if previous is None:
                raise ValueError("Brak sejfu.")

            verified_key = unlock_vault(
                old, previous
            )

            if verified_key != active_key:
                raise ValueError("Niezgodny klucz.")

            self.session.get_master_key()

            updated = rewrap_password(
                active_key,
                new,
                previous
            )

            self.session.get_master_key()

            update_vault_settings(
                previous,
                updated
            )

            self.accept()

        except Exception:

            if self.session.is_unlocked():

                self.status_label.setText(
                    "Nie udało się zmienić hasła. "
                    "Sprawdź wprowadzone dane."
                )

        finally:

            self.clear_passwords()

            if self.session.is_unlocked():
                self.save_button.setEnabled(True)


    def clear_passwords(self):

        for field in (
            self.old_password,
            self.new_password,
            self.confirm_password
        ):

            field.clear()


    def on_locked(self, reason):

        self.clear_passwords()
        self.status_label.clear()
        self.save_button.setEnabled(False)
        self.reject()


    def cleanup(self, *args):

        self.clear_passwords()
        self.status_label.clear()

        try:
            self.session.locked.disconnect(
                self.on_locked
            )
        except (RuntimeError, TypeError):
            pass

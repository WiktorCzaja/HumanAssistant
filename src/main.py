import sys

from PySide6.QtWidgets import (
    QApplication,
    QMainWindow,
    QWidget,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QHBoxLayout,
    QGridLayout,
    QMessageBox,
)
from PySide6.QtCore import Qt

from modules.reminder_manager import ReminderManager
from modules.general_reminder_manager import GeneralReminderManager
from modules.care_reminder_manager import CareReminderManager
from modules.backup_manager import BackupManager
from modules.database import BACKUP_DIR, DATA_DIR, USER_DIR
from modules.application_lock import ApplicationLock
from modules.storage_security import secure_directory


VERSION = "1.0"


class HumanAssistant(QMainWindow):

    def __init__(self):
        super().__init__()

        self.setWindowTitle("Human Assistant " + VERSION)
        self.resize(900, 650)
        self.setMinimumSize(320, 240)

        from PySide6.QtWidgets import QScrollArea, QFrame
        central = QWidget(self)
        self.setCentralWidget(central)
        outer = QVBoxLayout(central)
        outer.setContentsMargins(12, 8, 12, 8)
        outer.setSpacing(8)
        self.menu_scroll = QScrollArea(central)
        self.menu_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.menu_scroll.setWidgetResizable(True)
        menu = QWidget()
        self.menu_scroll.setWidget(menu)
        outer.addWidget(self.menu_scroll, 1)
        layout = QVBoxLayout(menu)
        layout.setContentsMargins(8, 6, 8, 6)
        layout.setSpacing(8)

        title = QLabel("Human Assistant")
        title.setObjectName("title")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)

        subtitle = QLabel(
            "Technologia w służbie człowieka"
        )
        subtitle.setAlignment(Qt.AlignmentFlag.AlignCenter)

        layout.addWidget(title)
        layout.addWidget(subtitle)

        question = QLabel("W czym możemy Ci pomóc?")
        question.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(question)

        grid = QGridLayout()
        grid.setSpacing(8)

        modules = [
            "Moje leki",
            "Kalendarz",
            "Moje zdrowie",
            "Przypomnienia",
            "Moje dokumenty",
            "Pomoc opiekuna",
            "Asystent głosowy",
        ]

        for index, name in enumerate(modules):
            button = QPushButton(name)
            button.setMinimumHeight(60)
            button.clicked.connect(
                lambda checked=False, n=name:
                self.open_module(n)
            )
            if name == "Asystent głosowy":

                grid.addWidget(
                    button, index // 2, 0, 1, 2
                )

            else:

                grid.addWidget(
                    button, index // 2, index % 2
                )

        layout.addLayout(grid, 1)

        help_button = QPushButton("Potrzebuję pomocy")
        help_button.setObjectName("helpButton")
        help_button.setMinimumHeight(60)
        help_button.clicked.connect(self.show_help)
        outer.addWidget(help_button)

        footer = QHBoxLayout()

        settings = QPushButton("Ustawienia")
        settings.clicked.connect(
            lambda: self.open_module("Ustawienia")
        )

        footer.addWidget(settings)
        footer.addStretch()
        footer.addWidget(QLabel("Wersja " + VERSION))

        outer.addLayout(footer)

        self.base_style = """
            QWidget {
                background-color: #edf4f2;
                color: #20352f;
                font-size: 18px;
            }

            QLabel#title {
                font-size: 36px;
                font-weight: bold;
                color: #246b60;
            }

            QPushButton {
                background-color: white;
                border: 2px solid #b8d0c8;
                border-radius: 10px;
                padding: 12px;
                font-size: 20px;
                font-weight: bold;
            }

            QPushButton:disabled {
                background-color: #e0e5e3;
                color: #788780;
                border: 2px solid #cbd4d0;
            }

            QPushButton:enabled:hover {
                background-color: #dceee8;
            }

            QPushButton:focus {
                border: 3px solid #246b60;
            }

            QPushButton#helpButton {
                background-color: #a52532;
                color: white;
                border: none;
            }

            QPushButton#helpButton:hover {
                background-color: #851c27;
            }

            QPushButton#helpButton:focus {
                border: 3px solid #20352f;
            }
        """
        self.apply_accessibility()

        self.reminder_manager = ReminderManager(self)

        self.reminder_manager.open_today.connect(
            self.open_today_medications
        )

        self.reminder_manager.error.connect(
            self.reminder_error
        )

        self.reminder_error_shown = False

        self.general_reminder_manager = GeneralReminderManager(self)

        self.general_reminder_manager.error.connect(
            self.reminder_error
        )

        self.care_reminder_manager = CareReminderManager(self)

        self.care_reminder_manager.error.connect(
            self.reminder_error
        )

        self.backup_error_shown = False

        self.backup_manager = BackupManager(
            BACKUP_DIR, self
        )

        self.backup_manager.failed.connect(
            self.backup_error
        )

        self.backup_manager.completed.connect(
            self.backup_completed
        )


    def apply_accessibility(self):
        import re
        from modules.accessibility import load_preferences

        prefs = load_preferences()
        scale = prefs["text_scale"] / 100

        style = re.sub(
            r"font-size:\s*(\d+)px",
            lambda m: f"font-size: {round(int(m[1]) * scale)}px",
            self.base_style
        )

        if prefs["large_buttons"]:
            style += """
                QPushButton {
                    padding: 16px;
                }
            """

        if prefs["high_contrast"]:
            style += """
                QWidget {
                    background-color: #000000;
                    color: #ffffff;
                }

                QLabel#title {
                    color: #ffffff;
                }

                QPushButton {
                    background-color: #151515;
                    color: #ffffff;
                    border: 2px solid #ffffff;
                }

                QPushButton:enabled:hover {
                    background-color: #333333;
                }

                QPushButton:disabled {
                    background-color: #202020;
                    color: #aaaaaa;
                    border: 2px solid #777777;
                }

                QPushButton:focus {
                    border: 3px solid #ffff00;
                }

                QPushButton#helpButton {
                    background-color: #a52532;
                    color: #ffffff;
                    border: 2px solid #ffffff;
                }

                QPushButton#helpButton:focus {
                    border: 3px solid #ffff00;
                }

                QLineEdit, QComboBox, QSpinBox,
                QTextEdit, QTableWidget {
                    background-color: #151515;
                    color: #ffffff;
                    border: 2px solid #ffffff;
                    selection-background-color: #ffff00;
                    selection-color: #000000;
                }
            """

        if prefs["high_contrast"]:
            style += """
                QTableWidget {
                    alternate-background-color: #292929;
                    gridline-color: #888888;
                }
                QHeaderView::section {
                    background-color: #333333;
                    color: white;
                }
                QCheckBox::indicator {
                    width: 22px;
                    height: 22px;
                    border: 2px solid white;
                    background-color: black;
                }
                QCheckBox::indicator:checked {
                    background-color: #ffff00;
                    border: 4px solid white;
                }
                QCheckBox:focus {
                    border: 2px solid #ffff00;
                }
            """

        from modules.checkbox_style import checkbox_style
        style += checkbox_style()
        self.setStyleSheet(style)

        for button in self.centralWidget().findChildren(QPushButton):
            if not hasattr(button, '_original_min_height'):
                button._original_min_height = button.minimumHeight()
            button.ensurePolished()
            button.setMinimumHeight(max(button._original_min_height,
                                        button.sizeHint().height()))

        self.menu_scroll.widget().layout().activate()
        self.centralWidget().layout().activate()

    def backup_completed(self, result):

        self.backup_error_shown = False

    def backup_error(self, message):

        if self.backup_error_shown:
            return

        self.backup_error_shown = True

        QMessageBox.warning(
            self,
            "Kopia zapasowa",
            "Nie udało się wykonać kopii zapasowej. "
            "Program spróbuje ponownie."
        )

    def start_reminders(self):

        try:
            self.reminder_manager.start()
            self.general_reminder_manager.start()
            self.care_reminder_manager.start()

        except Exception:
            self.reminder_error(
                "Nie udało się uruchomić przypomnień."
            )

    def reminder_error(self, message):

        if self.reminder_error_shown:
            return

        self.reminder_error_shown = True

        QMessageBox.warning(
            self,
            "Błąd przypomnień",
            message + "\\n\\n"
            "Nie polegaj wyłącznie na przypomnieniach programu."
        )

    def open_today_medications(self):

        from modules.today_medications import (
            TodayMedicationsDialog
        )

        for dialog in self.findChildren(
            TodayMedicationsDialog
        ):
            if dialog.isVisible():
                dialog.raise_()
                dialog.activateWindow()
                return

        parent = QApplication.activeModalWidget()

        if parent is None:
            parent = self

        dialog = TodayMedicationsDialog(parent)
        dialog.exec()
        dialog.deleteLater()

    def closeEvent(self, event):

        self.reminder_manager.stop()
        self.general_reminder_manager.stop()
        self.care_reminder_manager.stop()
        self.backup_manager.stop()
        super().closeEvent(event)

    def open_documents(self):

        self.open_secure_module("documents")

    def open_care(self):

        self.open_secure_module("care")

    def open_secure_module(self, kind):

        if kind not in ("documents", "care"):
            raise ValueError("Nieprawidlowy modul.")

        from PySide6.QtWidgets import QDialog

        from modules.document_repository import (
            init_documents,
            get_vault_settings
        )

        from modules.document_session import DocumentSession
        from modules.documents import DocumentsDialog
        from modules.care_repository import init_care
        from modules.care_menu import CareMenuDialog

        from modules.document_vault_setup import (
            DocumentVaultSetupDialog
        )

        from modules.document_vault_unlock import (
            DocumentVaultUnlockDialog
        )

        from modules.document_vault_recovery import (
            DocumentVaultRecoveryDialog
        )

        session = None
        master_key = None

        def authenticate(dialog):

            try:

                result = dialog.exec()

                key = getattr(
                    dialog, "master_key", None
                )

                recovery = getattr(
                    dialog, "recovery_requested", False
                )

                if result != QDialog.DialogCode.Accepted:
                    key = None

                return key, recovery

            finally:

                if hasattr(dialog, "master_key"):
                    dialog.master_key = None

                dialog.deleteLater()

        try:

            if kind == "care":
                init_care()
            else:
                init_documents()

            settings = get_vault_settings()

            if settings is None:

                master_key, _ = authenticate(
                    DocumentVaultSetupDialog(self)
                )

            else:

                master_key, recovery = authenticate(
                    DocumentVaultUnlockDialog(self)
                )

                if recovery and master_key is None:

                    master_key, _ = authenticate(
                        DocumentVaultRecoveryDialog(self)
                    )

            if master_key is None:
                return

            session = DocumentSession(self)

            session.open_session(master_key)
            self.care_reminder_manager.set_session(session)

            master_key = None

            dialog_class = (
                CareMenuDialog if kind == "care"
                else DocumentsDialog
            )

            dialog = dialog_class(
                session,
                self
            )

            try:

                if session.is_unlocked():
                    dialog.exec()

            finally:

                session.lock()
                dialog.cleanup()
                dialog.deleteLater()

        except Exception:

            if session is not None:
                session.lock()

            QMessageBox.warning(
                self,
                "Pomoc opiekuna"
                if kind == "care"
                else "Moje dokumenty",
                "Nie udało się otworzyć sejfu."
            )

        finally:

            master_key = None

            if session is not None:
                self.care_reminder_manager.set_session(None)
                session.close()
                session.deleteLater()


    def open_module(self, name):

        if name == "Asystent głosowy":

            from modules.voice_dialog import VoiceDialog

            dialog = VoiceDialog(self)
            selected_module = None

            try:
                dialog.exec()
                selected_module = dialog.selected_module
            finally:
                dialog.deleteLater()

            if selected_module is not None:
                self.open_module(selected_module)

            return

        if name == "Ustawienia":

            from modules.settings_dialog import SettingsDialog

            dialog = SettingsDialog(
                self.backup_manager, self
            )

            try:
                dialog.exec()
            finally:
                dialog.deleteLater()

            return


        if name == "Moje dokumenty":
            self.open_documents()
            return

        if name == "Pomoc opiekuna":
            self.open_care()
            return


        if name == "Moje zdrowie":
            from modules.health_menu import HealthMenuDialog
            dialog = HealthMenuDialog(self)

            try:
                dialog.exec()
            finally:
                dialog.deleteLater()

            return

        if name == "Kalendarz":
            from modules.calendar_dialog import CalendarDialog
            dialog = CalendarDialog(self)
            dialog.exec()
            dialog.deleteLater()
            return

        if name == "Przypomnienia":
            from modules.general_reminders import GeneralRemindersDialog
            dialog = GeneralRemindersDialog(self)
            dialog.exec()
            dialog.deleteLater()
            return
        if name == "Moje leki":
            from modules.medications import MedicationsDialog
            dialog = MedicationsDialog(self)
            dialog.exec()
            return

        QMessageBox.information(
            self,
            name,
            "Ten moduł jest w przygotowaniu."
        )

    def show_help(self):
        QMessageBox.information(
            self,
            "Pomoc",
            "W sytuacji zagrożenia życia zadzwoń pod 112.\n\n"
            "Program nie wykonuje połączeń alarmowych."
        )


if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setApplicationName("Human Assistant")
    try:
        secure_directory(USER_DIR)
        application_lock = ApplicationLock(DATA_DIR)

        acquired = application_lock.acquire()

    except Exception:
        QMessageBox.warning(
            None,
            "Human Assistant",
            "Nie udało się zabezpieczyć dostępu do danych."
        )
        sys.exit(1)

    if not acquired:
        QMessageBox.information(
            None,
            "Human Assistant",
            "Program jest już uruchomiony lub dane są zajęte."
        )
        sys.exit(0)

    if "--restore" in sys.argv:

        from modules.backup_restore_startup import run_restore

        restored = False

        try:
            restored = run_restore(application_lock)
        finally:
            if not restored:
                application_lock.release()

        if not restored:
            sys.exit(0)

    window = HumanAssistant()
    window.show()
    from modules.window_manager import fit_window
    from PySide6.QtCore import QTimer
    QTimer.singleShot(0, lambda: fit_window(window))

    app.aboutToQuit.connect(
        window.reminder_manager.stop
    )

    app.aboutToQuit.connect(
        window.general_reminder_manager.stop
    )

    app.aboutToQuit.connect(
        window.care_reminder_manager.stop
    )

    app.aboutToQuit.connect(
        window.backup_manager.stop
    )

    window.start_reminders()
    window.backup_manager.start()

    try:
        exit_code = app.exec()
    finally:
        try:
            window.reminder_manager.stop()
            window.general_reminder_manager.stop()
            window.care_reminder_manager.stop()
            window.backup_manager.stop()
        finally:
            application_lock.release()

    if exit_code == 73:

        import subprocess
        from pathlib import Path

        if getattr(sys, "frozen", False):
            command = [sys.executable, "--restore"]
        else:
            command = [
                sys.executable,
                str(Path(__file__).resolve()),
                "--restore"
            ]

        try:
            subprocess.Popen(command, shell=False)
            exit_code = 0

        except OSError:
            QMessageBox.warning(
                None,
                "Human Assistant",
                "Nie udało się uruchomić trybu odzyskiwania."
            )
            exit_code = 1

    sys.exit(exit_code)

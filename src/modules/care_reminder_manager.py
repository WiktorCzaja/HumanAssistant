import logging

from PySide6.QtCore import QObject, QTimer, Signal
from PySide6.QtWidgets import QApplication, QDialog

from modules.care_repository import init_care

from modules.care_notification_dialog import (
    CareNotificationDialog
)

from modules.care_reminder_repository import (
    get_due_care_reminders,
    acknowledge_care_reminder,
    refresh_care_reminders
)


class CareReminderManager(QObject):

    error = Signal(str)
    changed = Signal()

    def __init__(self, parent=None):

        super().__init__(parent)

        self.window = parent
        self.running = False
        self.busy = False
        self.error_shown = False
        self.session = None
        self.dialog = None

        self.timer = QTimer(self)
        self.timer.setInterval(1000)
        self.timer.timeout.connect(self.check)

    def start(self):

        if self.running:
            return

        init_care()

        self.running = True
        self.error_shown = False
        self.timer.start()

        QTimer.singleShot(0, self.check)

    def stop(self):

        self.running = False
        self.timer.stop()
        self.session = None

        if self.dialog is not None:
            self.dialog.reject()

    def set_session(self, session):

        self.session = session

        if session is not None:
            self.refresh()

    def refresh(self):

        if self.session is None:
            return

        if not self.session.is_unlocked():
            return

        refresh_care_reminders(
            self.session.get_master_key()
        )

    def check(self):

        if not self.running or self.busy:
            return

        for name in (
            "reminder_manager",
            "general_reminder_manager"
        ):

            manager = getattr(
                self.window, name, None
            )

            if manager and manager.busy:
                return

        if QApplication.activeModalWidget() is not None:
            return

        try:

            pending = get_due_care_reminders()

            if pending:
                self.show_reminder(pending[0])

            self.error_shown = False

        except Exception:

            if not self.error_shown:

                self.error_shown = True

                logging.exception(
                    "Blad przypomnienia opiekuna"
                )

                self.error.emit(
                    "Nie udalo sie sprawdzic "
                    "przypomnien opiekuna."
                )

    def show_reminder(self, reminder):

        self.busy = True

        try:

            self.dialog = CareNotificationDialog(
                self.window
            )

            result = self.dialog.exec()

            if not self.running:
                return

            if result != QDialog.DialogCode.Accepted:
                return

            acknowledged = acknowledge_care_reminder(
                reminder["id"],
                reminder["next_reminder_at"]
            )

            if acknowledged:

                self.refresh()
                self.changed.emit()

        finally:

            if self.dialog is not None:
                self.dialog.deleteLater()
                self.dialog = None

            self.busy = False

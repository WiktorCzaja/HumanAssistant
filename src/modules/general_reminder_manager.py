import logging
from datetime import datetime, timedelta

from PySide6.QtCore import QObject, QTimer, Signal
from PySide6.QtWidgets import QApplication

from modules.general_notification_dialog import (
    GeneralNotificationDialog
)

from modules.general_reminder_repository import (
    init_general_reminders,
    get_due_general_reminders,
    set_general_reminder_state,
    complete_general_reminder
)


class GeneralReminderManager(QObject):

    error = Signal(str)
    changed = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)

        self.window = parent
        self.running = False
        self.busy = False

        self.timer = QTimer(self)
        self.timer.setInterval(1000)
        self.timer.timeout.connect(self.check)

    def start(self):
        if self.running:
            return

        init_general_reminders()

        self.running = True
        self.timer.start()

        QTimer.singleShot(0, self.check)

    def stop(self):
        self.running = False
        self.timer.stop()

    def check(self):
        if not self.running or self.busy:
            return

        medication_manager = getattr(
            self.window,
            "reminder_manager",
            None
        )

        if medication_manager and medication_manager.busy:
            return

        try:
            pending = get_due_general_reminders()

            if not pending:
                return

            self.show_reminder(pending[0])

        except Exception:
            logging.exception(
                "Blad przypomnienia ogolnego"
            )

            self.error.emit(
                "Nie udalo sie sprawdzic "
                "przypomnien ogolnych."
            )

    def show_reminder(self, reminder):
        self.busy = True

        reminder_id = reminder["id"]

        try:
            if not set_general_reminder_state(
                reminder_id, "shown"
            ):
                return

            parent = QApplication.activeModalWidget()

            if parent is None:
                parent = self.window

            dialog = GeneralNotificationDialog(
                reminder, parent
            )

            try:
                dialog.exec()
                action = dialog.action
            finally:
                dialog.deleteLater()

            if not self.running:
                return

            if action == "complete":
                complete_general_reminder(
                    reminder_id
                )

            elif action == "dismiss":
                set_general_reminder_state(
                    reminder_id,
                    "dismissed"
                )

            else:
                deadline = (
                    datetime.now()
                    + timedelta(minutes=10)
                )

                set_general_reminder_state(
                    reminder_id,
                    "snoozed",
                    deadline
                )

            self.changed.emit()

        finally:
            self.busy = False

import logging

from datetime import datetime, timedelta

from PySide6.QtCore import QObject, QTimer, Signal

from modules.reminders import get_pending_reminders
from modules.reminder_dialog import ReminderDialog

from modules.reminder_repository import (
    init_reminders,
    save_reminder_state
)


class ReminderManager(QObject):

    open_today = Signal()
    error = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)

        self.window = parent
        self.busy = False
        self.running = False

        self.timer = QTimer(self)
        self.timer.setInterval(1000)
        self.timer.timeout.connect(self.check)

    def start(self):

        if self.running:
            return

        init_reminders()

        self.running = True
        self.timer.start()

        QTimer.singleShot(0, self.check)

    def stop(self):

        self.running = False
        self.timer.stop()

    def make_key(self, medication, day):

        return (
            medication["medication_id"],
            day.isoformat(),
            medication["scheduled_time"]
        )

    def check(self):

        if not self.running or self.busy:
            return

        general_manager = getattr(
            self.window,
            "general_reminder_manager",
            None
        )

        if general_manager and general_manager.busy:
            return

        try:
            now = datetime.now()

            pending = get_pending_reminders(now)

            if not pending:
                return

            medication = dict(pending[0])

            key = self.make_key(
                medication, now.date()
            )

            medication["overdue"] = (
                medication["scheduled_time"]
                < now.strftime("%H:%M")
            )

            self.show_reminder(key, medication)

        except Exception:

            logging.exception(
                "Blad przypomnienia"
            )

            self.error.emit(
                "Nie udalo sie sprawdzic przypomnien."
            )

    def show_reminder(self, key, medication):

        self.busy = True

        try:

            save_reminder_state(key, "shown")

            dialog = ReminderDialog(
                medication, self.window
            )

            dialog.exec()

            if dialog.action == "snooze":

                deadline = (
                    datetime.now()
                    + timedelta(minutes=10)
                )

                save_reminder_state(
                    key,
                    "snoozed",
                    deadline
                )

            else:

                save_reminder_state(
                    key,
                    "dismissed"
                )

                if dialog.action == "open":
                    self.open_today.emit()

        finally:
            self.busy = False

        if self.running:
            QTimer.singleShot(0, self.check)

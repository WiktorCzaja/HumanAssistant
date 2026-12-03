import tempfile

from pathlib import Path
from datetime import datetime, timedelta
from unittest.mock import patch
from contextlib import closing

from PySide6.QtWidgets import QApplication

from modules import database
from modules.medication_repository import save_medication
from modules.reminder_manager import ReminderManager

from modules.reminder_repository import (
    init_reminders,
    get_reminder_state,
    save_reminder_state
)


def run_tests():

    app = QApplication.instance() or QApplication([])

    with tempfile.TemporaryDirectory() as directory:

        database.DATA_DIR = Path(directory)
        database.DB_PATH = Path(directory) / "test.db"

        init_reminders()

        now = datetime.now()
        today = now.date().isoformat()
        hour = now.strftime("%H:%M")

        values = {
            "name": "Lek testowy A",
            "strength": "10",
            "strength_unit": "mg",
            "dose_amount": "1",
            "dose_unit": "tabletka",
            "notes": "Test menedzera",
            "reminder": 1,
            "days": [now.weekday()],
            "times": [hour]
        }

        medication_id = save_medication(values)
        key = (medication_id, today, hour)

        with patch(
            "modules.reminder_manager.ReminderDialog"
        ) as dialog, patch(
            "modules.reminder_manager.QTimer.singleShot"
        ):

            instance = dialog.return_value

            manager = ReminderManager()
            manager.start()

            instance.action = "snooze"

            manager.check()

            assert dialog.call_count == 1

            state = get_reminder_state(key)

            assert state["status"] == "snoozed"

            print("Automatyczne przypomnienie: OK")
            print("Trwaly zapis odroczenia: OK")

            deadline = datetime.fromisoformat(
                state["snoozed_until"]
            )

            remaining = (
                deadline - datetime.now()
            ).total_seconds()

            assert 595 <= remaining <= 600

            print("Czas odroczenia 10 minut: OK")

            manager.check()

            assert dialog.call_count == 1

            print("Blokada powielania: OK")

            manager.stop()

            manager = ReminderManager()
            manager.start()
            manager.check()

            assert dialog.call_count == 1

            print("Odtworzenie odroczenia po restarcie: OK")

            save_reminder_state(
                key,
                "snoozed",
                datetime.now() - timedelta(seconds=1)
            )

            instance.action = "dismiss"

            manager.check()

            assert dialog.call_count == 2

            assert get_reminder_state(key)[
                "status"
            ] == "dismissed"

            print("Powiadomienie po odroczeniu: OK")
            print("Trwaly zapis zamkniecia: OK")

            manager.stop()

            manager = ReminderManager()
            manager.start()
            manager.check()

            assert dialog.call_count == 2

            print("Blokada powiadomienia po restarcie: OK")

            save_reminder_state(key, "shown")

            instance.action = "open"

            opened = []

            manager.open_today.connect(
                lambda: opened.append(True)
            )

            manager.check()

            assert dialog.call_count == 3
            assert opened == [True]

            print("Odzyskanie przerwanego przypomnienia: OK")
            print("Sygnal otwarcia dzisiejszych lekow: OK")

            manager.stop()
            manager.check()

            assert dialog.call_count == 3
            assert not manager.busy
            assert not manager.running

            print("Zatrzymanie menedzera: OK")

        with closing(database.get_connection()) as conn:

            assert conn.execute(
                "SELECT COUNT(*) FROM medication_history"
            ).fetchone()[0] == 0

            print("Brak automatycznego potwierdzania lekow: OK")

            assert conn.execute(
                "PRAGMA integrity_check"
            ).fetchone()[0] == "ok"

            assert not conn.execute(
                "PRAGMA foreign_key_check"
            ).fetchall()

            print("Integralnosc bazy: OK")

        print("\nWSZYSTKIE TESTY ZAKONCZONE POMYSLNIE")


if __name__ == "__main__":
    run_tests()

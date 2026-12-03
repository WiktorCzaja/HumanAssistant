import tempfile

from pathlib import Path
from datetime import datetime, timedelta
from contextlib import closing

from modules import database
from modules.medication_history import init_history
from modules.medication_repository import save_medication
from modules.medication_intake import (
    confirm_intake,
    cancel_intake
)
from modules.reminders import get_due_reminders


def run_tests():
    with tempfile.TemporaryDirectory() as directory:

        database.DATA_DIR = Path(directory)
        database.DB_PATH = Path(directory) / "test.db"

        init_history()

        now = datetime.now()
        hour = now.strftime("%H:%M")
        today = now.date().isoformat()

        values = {
            "name": "Lek testowy A",
            "strength": "10",
            "strength_unit": "mg",
            "dose_amount": "1",
            "dose_unit": "tabletka",
            "notes": "Test przypomnien",
            "reminder": 1,
            "days": [now.weekday()],
            "times": [hour]
        }

        medication_id = save_medication(values)

        assert len(get_due_reminders(now)) == 1
        print("Aktywne przypomnienie: OK")

        assert len(get_due_reminders(
            now - timedelta(minutes=1)
        )) == 0
        print("Brak przedwczesnego przypomnienia: OK")

        assert len(get_due_reminders(
            now + timedelta(minutes=1)
        )) == 0
        print("Kontrola godziny: OK")

        assert len(get_due_reminders(
            now + timedelta(days=1)
        )) == 0
        print("Kontrola dnia tygodnia: OK")

        values["reminder"] = 0
        save_medication(values, medication_id)

        assert len(get_due_reminders(now)) == 0
        print("Wylaczone przypomnienie: OK")

        values["reminder"] = 1
        save_medication(values, medication_id)

        assert confirm_intake(
            medication_id, hour, today
        )

        assert len(get_due_reminders(now)) == 0
        print("Pominiecie potwierdzonej dawki: OK")

        assert cancel_intake(
            medication_id, hour, today
        )

        assert len(get_due_reminders(now)) == 1
        print("Cofniecie potwierdzenia: OK")

        with closing(database.get_connection()) as conn:
            with conn:
                conn.execute("""
                    UPDATE medications
                    SET active = 0
                    WHERE id = ?
                """, (medication_id,))

        assert len(get_due_reminders(now)) == 0
        print("Pominiecie nieaktywnego leku: OK")

        with closing(database.get_connection()) as conn:
            assert conn.execute(
                "PRAGMA integrity_check"
            ).fetchone()[0] == "ok"

        print("Integralnosc bazy testowej: OK")

        print("\nWSZYSTKIE TESTY ZAKONCZONE POMYSLNIE")


if __name__ == "__main__":
    run_tests()

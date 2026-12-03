import tempfile

from pathlib import Path
from datetime import datetime, timedelta

from modules import database
from modules.medication_repository import save_medication
from modules.medication_intake import confirm_intake

from modules.reminder_repository import (
    init_reminders,
    save_reminder_state
)

from modules.reminders import get_pending_reminders


def run_tests():

    with tempfile.TemporaryDirectory() as directory:

        database.DATA_DIR = Path(directory)
        database.DB_PATH = Path(directory) / "test.db"

        init_reminders()

        now = datetime.now().replace(
            hour=10,
            minute=0,
            second=0,
            microsecond=0
        )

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
            "times": ["08:00", "10:00", "18:00"]
        }

        medication_id = save_medication(values)

        key = (medication_id, today, "08:00")

        def hours(moment):
            return [
                row["scheduled_time"]
                for row in get_pending_reminders(moment)
            ]

        assert hours(now) == ["08:00", "10:00"]
        print("Wykrywanie zaleglych przypomnien: OK")

        assert hours(now.replace(hour=7)) == []
        print("Blokada przedwczesnych przypomnien: OK")

        assert "18:00" not in hours(now)
        print("Pomijanie przyszlych terminow: OK")

        save_reminder_state(key, "shown")

        assert "08:00" in hours(now)
        print("Odzyskanie przypomnienia po awarii: OK")

        deadline = now + timedelta(minutes=10)

        save_reminder_state(
            key, "snoozed", deadline
        )

        assert "08:00" not in hours(now)
        print("Respektowanie odroczenia: OK")

        assert "08:00" not in hours(
            deadline - timedelta(seconds=1)
        )
        print("Blokada przed koncem odroczenia: OK")

        assert "08:00" in hours(deadline)
        print("Wznowienie po odroczeniu: OK")

        init_reminders()

        assert "08:00" not in hours(now)
        assert "08:00" in hours(deadline)
        print("Odtworzenie zapisanego odroczenia: OK")

        save_reminder_state(key, "dismissed")

        assert "08:00" not in hours(deadline)
        print("Blokada zamknietych przypomnien: OK")

        assert confirm_intake(
            medication_id, "10:00", today
        )

        assert "10:00" not in hours(now)
        print("Pomijanie potwierdzonych lekow: OK")

        assert hours(now + timedelta(days=1)) == []
        print("Pomijanie poprzedniego dnia: OK")

        assert hours(now.replace(hour=19)) == ["18:00"]
        print("Obsluga kolejnego terminu: OK")

        print("\nWSZYSTKIE TESTY ZAKONCZONE POMYSLNIE")


if __name__ == "__main__":
    run_tests()

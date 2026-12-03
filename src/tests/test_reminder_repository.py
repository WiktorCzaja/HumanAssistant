import tempfile

from pathlib import Path
from datetime import datetime, timedelta
from contextlib import closing

from modules import database
from modules.medication_repository import save_medication

from modules.reminder_repository import (
    init_reminders,
    get_reminder_state,
    save_reminder_state,
    get_reminder_states
)


def run_tests():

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
            "notes": "Test przypomnien",
            "reminder": 1,
            "days": [now.weekday()],
            "times": [hour]
        }

        medication_id = save_medication(values)
        key = (medication_id, today, hour)

        assert get_reminder_state(key) is None
        print("Brak poczatkowego wpisu: OK")

        save_reminder_state(key, "pending")

        state = get_reminder_state(key)
        assert state["status"] == "pending"
        print("Zapis przypomnienia: OK")

        save_reminder_state(key, "shown")

        state = get_reminder_state(key)
        assert state["status"] == "shown"
        assert state["shown_at"] is not None

        shown_at = state["shown_at"]

        print("Zapis czasu wyswietlenia: OK")

        deadline = now + timedelta(minutes=10)

        save_reminder_state(
            key, "snoozed", deadline
        )

        state = get_reminder_state(key)

        assert state["status"] == "snoozed"

        assert state["snoozed_until"] == (
            deadline.isoformat(timespec="seconds")
        )

        print("Trwaly zapis odroczenia: OK")

        init_reminders()

        state = get_reminder_state(key)

        assert state["status"] == "snoozed"
        assert state["shown_at"] == shown_at

        print("Zachowanie odroczenia po inicjalizacji: OK")

        save_reminder_state(key, "dismissed")

        state = get_reminder_state(key)

        assert state["status"] == "dismissed"
        assert state["snoozed_until"] is None

        print("Zamkniecie przypomnienia: OK")

        assert len(get_reminder_states(today)) == 1

        print("Blokada powielania rekordow: OK")

        try:
            save_reminder_state(key, "invalid")
        except ValueError:
            print("Kontrola nieprawidlowego stanu: OK")
        else:
            raise AssertionError("Brak walidacji")

        with closing(database.get_connection()) as conn:

            assert conn.execute(
                "SELECT COUNT(*) FROM medication_history"
            ).fetchone()[0] == 0

            print("Niezaleznosc historii przyjmowania: OK")

            with conn:
                conn.execute(
                    "DELETE FROM medications WHERE id = ?",
                    (medication_id,)
                )

            assert get_reminder_state(key) is None

            print("Usuwanie przypomnien po usunieciu leku: OK")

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

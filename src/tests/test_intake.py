import tempfile
from pathlib import Path
from datetime import date
from contextlib import closing

from modules import database
from modules.medication_history import init_history
from modules.medication_repository import save_medication
from modules.medication_intake import (
    get_today_medications,
    confirm_intake,
    cancel_intake,
    get_history
)


def run_tests():
    with tempfile.TemporaryDirectory() as directory:

        database.DATA_DIR = Path(directory)
        database.DB_PATH = (
            Path(directory) / "test.db"
        )

        init_history()

        today = date.today().isoformat()

        medication_id = save_medication({
            "name": "Lek testowy A",
            "strength": "10",
            "strength_unit": "mg",
            "dose_amount": "1",
            "dose_unit": "tabletka",
            "notes": "Test automatyczny",
            "reminder": 0,
            "days": list(range(7)),
            "times": ["08:00", "20:00"]
        })

        rows = get_today_medications()
        assert len(rows) == 2
        print("Harmonogram dzienny: OK")

        assert confirm_intake(
            medication_id, "08:00", today
        )
        print("Potwierdzenie przyjęcia: OK")

        assert not confirm_intake(
            medication_id, "08:00", today
        )
        print("Blokada podwójnego potwierdzenia: OK")

        rows = get_today_medications()
        assert rows[0]["confirmed_at"] is not None
        print("Odczyt potwierdzenia: OK")

        assert cancel_intake(
            medication_id, "08:00", today
        )
        print("Cofnięcie potwierdzenia: OK")

        assert not cancel_intake(
            medication_id, "08:00", today
        )
        print("Blokada podwójnego cofnięcia: OK")

        assert confirm_intake(
            medication_id, "08:00", today
        )
        print("Ponowne potwierdzenie: OK")

        history = get_history(today, today)
        assert len(history) == 1
        assert history[0]["cancelled_at"] is None
        print("Historia przyjmowania: OK")

        try:
            confirm_intake(
                medication_id, "12:34", today
            )
        except ValueError:
            print("Blokada nieplanowanej dawki: OK")
        else:
            raise AssertionError(
                "Zapisano nieplanowaną dawkę."
            )

        with closing(database.get_connection()) as conn:
            with conn:
                conn.execute("""
                    DELETE FROM medications
                    WHERE id = ?
                """, (medication_id,))

        history = get_history(today, today)
        assert len(history) == 1
        print("Zachowanie historii po usunięciu leku: OK")

        assert len(get_today_medications()) == 0
        print("Usunięcie harmonogramu: OK")

        with closing(database.get_connection()) as conn:
            result = conn.execute(
                "PRAGMA integrity_check"
            ).fetchone()[0]

            assert result == "ok"

        print("Integralność bazy testowej: OK")
        print("\nWSZYSTKIE TESTY ZAKOŃCZONE POMYŚLNIE")


if __name__ == "__main__":
    run_tests()

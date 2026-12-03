import tempfile
from pathlib import Path

from modules import database
from modules.general_reminder_repository import (
    init_general_reminders,
    add_general_reminder,
    get_general_reminders,
    get_general_reminder,
    update_general_reminder,
    delete_general_reminder,
    complete_general_reminder,
    restore_general_reminder
)


def check(name, condition):
    if not condition:
        raise AssertionError(name)
    print("OK:", name)


with tempfile.TemporaryDirectory() as tmp:
    database.DATA_DIR = Path(tmp)
    database.DB_PATH = Path(tmp) / "test.db"

    init_general_reminders()

    check("Pusta baza",
          len(get_general_reminders()) == 0)

    reminder_id = add_general_reminder(
        "Wizyta testowa",
        "Opis testowy",
        "wizyta",
        "2030-12-01",
        "12:00"
    )

    check("Dodawanie", reminder_id > 0)

    row = get_general_reminder(reminder_id)

    check("Odczyt", row["title"] == "Wizyta testowa")
    check("Stan poczatkowy", row["status"] == "pending")
    check("Lista przypomnien",
          len(get_general_reminders()) == 1)

    result = update_general_reminder(
        reminder_id,
        "Badanie testowe",
        "Nowy opis",
        "badanie",
        "2030-12-02",
        "13:30"
    )

    check("Edycja", result)

    row = get_general_reminder(reminder_id)

    check("Zapis zmian",
          row["title"] == "Badanie testowe"
          and row["scheduled_date"] == "2030-12-02"
          and row["scheduled_time"] == "13:30")

    check("Zakonczenie",
          complete_general_reminder(reminder_id))

    row = get_general_reminder(reminder_id)

    check("Stan zakonczony",
          row["status"] == "completed"
          and row["active"] == 0
          and row["completed_at"] is not None)

    check("Blokada ponownego zakonczenia",
          not complete_general_reminder(reminder_id))

    check("Przywracanie",
          restore_general_reminder(reminder_id))

    row = get_general_reminder(reminder_id)

    check("Ponowna aktywacja",
          row["status"] == "pending"
          and row["active"] == 1
          and row["completed_at"] is None)

    try:
        add_general_reminder(
            "", "", "inne",
            "2030-12-01", "12:00"
        )
    except ValueError:
        check("Blokada pustego tytulu", True)
    else:
        raise AssertionError("Pusty tytul")

    try:
        add_general_reminder(
            "Test", "", "inne",
            "2030-99-99", "12:00"
        )
    except ValueError:
        check("Blokada nieprawidlowej daty", True)
    else:
        raise AssertionError("Nieprawidlowa data")

    try:
        add_general_reminder(
            "Test", "", "inne",
            "2030-12-01", "25:00"
        )
    except ValueError:
        check("Blokada nieprawidlowej godziny", True)
    else:
        raise AssertionError("Nieprawidlowa godzina")

    check("Usuwanie",
          delete_general_reminder(reminder_id))

    check("Brak usunietego wpisu",
          get_general_reminder(reminder_id) is None)

    check("Pusta lista po usunieciu",
          len(get_general_reminders()) == 0)

    conn = database.get_connection()

    check("Wersja bazy",
          conn.execute(
              "PRAGMA user_version"
          ).fetchone()[0] == 5)

    check("Integralnosc bazy",
          conn.execute(
              "PRAGMA integrity_check"
          ).fetchone()[0] == "ok")

    conn.close()

print("\nWSZYSTKIE TESTY ZALICZONE: 20/20")

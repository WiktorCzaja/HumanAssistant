import tempfile
from pathlib import Path
from datetime import datetime, timedelta

from modules import database

from modules.general_reminder_repository import (
    init_general_reminders,
    add_general_reminder,
    get_general_reminder,
    get_due_general_reminders,
    set_general_reminder_state,
    complete_general_reminder,
    restore_general_reminder
)

results = []


def check(name, condition):
    if not condition:
        raise AssertionError(name)

    results.append(name)
    print("OK:", name)


with tempfile.TemporaryDirectory() as tmp:
    database.DATA_DIR = Path(tmp)
    database.DB_PATH = Path(tmp) / "test.db"

    init_general_reminders()

    now = datetime.now().replace(
        second=0, microsecond=0
    )

    scheduled = now + timedelta(minutes=5)

    rid = add_general_reminder(
        "Wizyta testowa",
        "Test automatyczny",
        "Wizyta lekarska",
        scheduled.date().isoformat(),
        scheduled.strftime("%H:%M")
    )

    def due(moment):
        return any(
            row["id"] == rid
            for row in get_due_general_reminders(moment)
        )

    check("Brak przed terminem",
          not due(now))

    check("Wykrycie w terminie",
          due(scheduled))

    check("Wykrycie po terminie",
          due(scheduled + timedelta(minutes=5)))

    check("Wykrycie nastepnego dnia",
          due(scheduled + timedelta(days=1)))

    check("Zapis wyswietlenia",
          set_general_reminder_state(rid, "shown"))

    check("Zapis godziny wyswietlenia",
          get_general_reminder(rid)["shown_at"]
          is not None)

    check("Odzyskanie po przerwaniu programu",
          due(scheduled))

    deadline = scheduled + timedelta(minutes=10)

    check("Odroczenie",
          set_general_reminder_state(
              rid, "snoozed", deadline
          ))

    check("Brak przed koncem odroczenia",
          not due(deadline - timedelta(seconds=1)))

    check("Koniec odroczenia",
          due(deadline))

    init_general_reminders()

    check("Zachowanie odroczenia w bazie",
          get_general_reminder(rid)["status"]
          == "snoozed")

    check("Zachowanie terminu odroczenia",
          get_general_reminder(rid)["snoozed_until"]
          == deadline.isoformat(timespec="seconds"))

    check("Zamkniecie powiadomienia",
          set_general_reminder_state(
              rid, "dismissed"
          ))

    check("Brak ponownego powiadomienia",
          not due(deadline))

    check("Przywrocenie przypomnienia",
          restore_general_reminder(rid))

    check("Ponowne wykrycie",
          due(deadline))

    check("Oznaczenie jako wykonane",
          complete_general_reminder(rid))

    check("Brak powiadomienia po wykonaniu",
          not due(deadline))

    check("Ochrona zakonczonego przypomnienia",
          not set_general_reminder_state(
              rid, "shown"
          ))

    conn = database.get_connection()

    check("Integralnosc bazy",
          conn.execute(
              "PRAGMA integrity_check"
          ).fetchone()[0] == "ok")

    conn.close()

print(
    f"\nWSZYSTKIE TESTY ZALICZONE: "
    f"{len(results)}/20"
)

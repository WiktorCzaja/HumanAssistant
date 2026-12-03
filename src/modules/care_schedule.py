from datetime import date, time

from modules.care_profile import validate_text


CARE_RECURRENCES = {
    "once": "Jednorazowo",
    "daily": "Codziennie",
    "weekly": "Wybrane dni tygodnia"
}

CARE_WEEKDAYS = {
    0: "Poniedziałek",
    1: "Wtorek",
    2: "Środa",
    3: "Czwartek",
    4: "Piątek",
    5: "Sobota",
    6: "Niedziela"
}


def validate_schedule(
    start_date,
    scheduled_time,
    recurrence="daily",
    weekdays=None,
    end_date="",
    reminder_minutes=0,
    reminder_enabled=False,
    notes="",
    active=True
):

    start = date.fromisoformat(start_date)

    end = (
        date.fromisoformat(end_date)
        if end_date else None
    )

    if end is not None and end < start:
        raise ValueError(
            "Data zakonczenia jest wczesniejsza."
        )

    if not isinstance(scheduled_time, str):
        raise ValueError("Nieprawidlowa godzina.")

    parsed_time = time.fromisoformat(scheduled_time)

    if (
        parsed_time.second
        or parsed_time.microsecond
        or parsed_time.tzinfo is not None
        or parsed_time.strftime("%H:%M") != scheduled_time
    ):
        raise ValueError("Wymagany format HH:MM.")

    if recurrence not in CARE_RECURRENCES:
        raise ValueError("Nieprawidlowe powtarzanie.")

    if weekdays is None:
        weekdays = []

    if not isinstance(weekdays, (list, tuple)):
        raise ValueError("Nieprawidlowe dni tygodnia.")

    if any(
        type(day) is not int or day not in CARE_WEEKDAYS
        for day in weekdays
    ):
        raise ValueError("Nieprawidlowy dzien tygodnia.")

    weekdays = sorted(set(weekdays))

    if recurrence == "weekly" and not weekdays:
        raise ValueError("Wybierz dni tygodnia.")

    if recurrence != "weekly":
        weekdays = []

    if recurrence == "once":
        end = start

    if type(reminder_minutes) is not int:
        raise ValueError("Nieprawidlowe przypomnienie.")

    if not 0 <= reminder_minutes <= 1440:
        raise ValueError("Przypomnienie poza zakresem.")

    if not isinstance(reminder_enabled, bool):
        raise ValueError("Nieprawidlowy status przypomnienia.")

    if not isinstance(active, bool):
        raise ValueError("Nieprawidlowy status harmonogramu.")

    return {
        "start_date": start.isoformat(),
        "scheduled_time": scheduled_time,
        "recurrence": recurrence,
        "weekdays": weekdays,
        "end_date": end.isoformat() if end else "",
        "reminder_minutes": reminder_minutes,
        "reminder_enabled": reminder_enabled and active,
        "notes": validate_text(notes, "Uwagi", 10000),
        "active": active
    }

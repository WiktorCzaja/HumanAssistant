from datetime import datetime

from modules.calendar_repository import (
    get_calendar_medications,
    get_calendar_events
)

from modules.general_reminder_repository import (
    get_general_reminders
)


def confirmed(row):
    return (
        row["confirmed_at"] is not None
        and row["cancelled_at"] is None
    )


def medication_information(mode, now=None):
    now = now or datetime.now()

    rows = get_calendar_medications(
        now.date().isoformat()
    )

    if not rows:
        return "Brak leków zaplanowanych na dzisiaj."

    overdue = False

    if mode == "next":
        overdue = any(
            not confirmed(row)
            and row["scheduled_time"] < now.strftime("%H:%M")
            for row in rows
        )

        rows = [
            row for row in rows
            if not confirmed(row)
            and row["scheduled_time"] >= now.strftime("%H:%M")
        ]

        if not rows:
            return (
                "Brak kolejnych niepotwierdzonych "
                "terminów na dzisiaj. "
                + (
                    "Są wcześniejsze terminy bez potwierdzenia. "
                    "Sprawdź moduł Moje leki."
                    if overdue else ""
                )
            )

        first_time = min(
            row["scheduled_time"] for row in rows
        )

        rows = [
            row for row in rows
            if row["scheduled_time"] == first_time
        ]

    lines = []

    for row in rows:
        status = (
            "Przyjęcie potwierdzone."
            if confirmed(row)
            else "Brak potwierdzenia przyjęcia."
        )

        lines.append(
            f"{row['name']}. "
            f"Zaplanowana godzina {row['scheduled_time']}. "
            f"{status}"
        )

    if overdue:
        lines.append(
            "Są również wcześniejsze terminy "
            "bez potwierdzenia przyjęcia."
        )

    return " ".join(lines)


def active_reminder(row):
    return (
        bool(row["active"])
        and row["status"] not in (
            "completed", "dismissed"
        )
    )


def reminder_deadline(row):
    if (
        row["status"] == "snoozed"
        and row["snoozed_until"]
    ):
        return datetime.fromisoformat(
            row["snoozed_until"]
        )

    return datetime.fromisoformat(
        row["scheduled_date"] + "T"
        + row["scheduled_time"]
    )


def format_reminders(rows, now):
    rows = [
        row for row in rows
        if active_reminder(row)
    ]

    if not rows:
        return "Brak aktywnych przypomnień."

    rows.sort(key=reminder_deadline)

    lines = []

    for row in rows[:10]:
        deadline = reminder_deadline(row)

        status = (
            "Termin już minął."
            if deadline < now
            else ""
        )

        lines.append(
            f"{row['title']}. "
            f"Termin {deadline:%d.%m.%Y}, "
            f"godzina {deadline:%H:%M}. "
            f"{status}"
        )

    if len(rows) > 10:
        lines.append(
            "Pozostałe przypomnienia znajdziesz "
            "w module Przypomnienia."
        )

    return " ".join(lines)


def reminder_information(now=None):
    now = now or datetime.now()

    return format_reminders(
        get_general_reminders(), now
    )


def calendar_information(now=None):
    now = now or datetime.now()

    events = get_calendar_events(
        now.date().isoformat()
    )

    return (
        "Dzisiejszy harmonogram leków. "
        + medication_information("today", now)
        + " Dzisiejsze wydarzenia. "
        + format_reminders(events, now)
    )

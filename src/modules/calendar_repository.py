from datetime import date
from contextlib import closing

from modules.database import get_connection


def get_calendar_medications(selected_date):

    day = date.fromisoformat(selected_date)

    with closing(get_connection()) as conn:
        return [
            dict(row)
            for row in conn.execute("""
                SELECT
                    m.id AS medication_id,
                    m.name,
                    m.strength,
                    m.strength_unit,
                    m.dosage,
                    s.time AS scheduled_time,
                    h.confirmed_at,
                    h.cancelled_at
                FROM medications AS m
                JOIN medication_schedule AS s
                    ON s.medication_id = m.id
                LEFT JOIN medication_history AS h
                    ON h.medication_id = m.id
                    AND h.scheduled_date = ?
                    AND h.scheduled_time = s.time
                WHERE m.active = 1
                    AND s.weekday = ?
                ORDER BY s.time, m.name
            """, (
                day.isoformat(),
                day.weekday()
            ))
        ]


def get_calendar_events(selected_date):

    day = date.fromisoformat(selected_date)

    with closing(get_connection()) as conn:
        return [
            dict(row)
            for row in conn.execute("""
                SELECT *
                FROM general_reminders
                WHERE scheduled_date = ?
                ORDER BY scheduled_time, id
            """, (day.isoformat(),))
        ]


def get_calendar_day_flags(selected_date):

    from datetime import datetime

    day = date.fromisoformat(selected_date)
    now = datetime.now()

    medications = (
        get_calendar_medications(selected_date)
        if day >= now.date()
        else []
    )

    events = get_calendar_events(selected_date)

    overdue = False

    for event in events:

        if not event["active"]:
            continue

        if event["status"] == "snoozed":
            deadline = event["snoozed_until"]
        else:
            deadline = (
                event["scheduled_date"] + "T" +
                event["scheduled_time"]
            )

        if deadline:
            if datetime.fromisoformat(deadline) < now:
                overdue = True
                break

    return {
        "medications": bool(medications),
        "events": bool(events),
        "overdue": overdue
    }


def get_calendar_medication_history(selected_date):

    day = date.fromisoformat(selected_date)

    with closing(get_connection()) as conn:
        return [
            dict(row)
            for row in conn.execute("""
                SELECT
                    medication_id,
                    medication_name,
                    strength,
                    dosage,
                    scheduled_date,
                    scheduled_time,
                    confirmed_at,
                    cancelled_at
                FROM medication_history
                WHERE scheduled_date = ?
                ORDER BY scheduled_time, medication_name
            """, (day.isoformat(),))
        ]

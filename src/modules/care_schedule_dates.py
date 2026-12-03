from datetime import date, datetime, time, timedelta

from modules.care_schedule import validate_schedule


def occurs_on(schedule, day):

    schedule = validate_schedule(**schedule)

    if type(day) is not date:
        raise ValueError("Nieprawidlowa data.")

    if not schedule["active"]:
        return False

    start = date.fromisoformat(schedule["start_date"])

    if day < start:
        return False

    if schedule["end_date"]:
        end = date.fromisoformat(schedule["end_date"])

        if day > end:
            return False

    recurrence = schedule["recurrence"]

    if recurrence == "once":
        return day == start

    if recurrence == "daily":
        return True

    return day.weekday() in schedule["weekdays"]


def next_occurrence(schedule, after=None):

    schedule = validate_schedule(**schedule)

    if not schedule["active"]:
        return None

    if after is None:
        after = datetime.now()

    if not isinstance(after, datetime):
        raise ValueError("Nieprawidlowy termin.")

    if after.tzinfo is not None:
        raise ValueError("Wymagany lokalny czas.")

    start = date.fromisoformat(schedule["start_date"])
    scheduled_time = time.fromisoformat(
        schedule["scheduled_time"]
    )

    first_day = max(start, after.date())

    for offset in range(8):

        if offset > (date.max - first_day).days:
            break

        day = first_day + timedelta(days=offset)

        if not occurs_on(schedule, day):
            continue

        candidate = datetime.combine(
            day, scheduled_time
        )

        if candidate >= after:
            return candidate

    return None


def next_reminder(schedule, after=None):

    schedule = validate_schedule(**schedule)

    if not schedule["reminder_enabled"]:
        return None

    if after is None:
        after = datetime.now()

    if not isinstance(after, datetime):
        raise ValueError("Nieprawidlowy termin.")

    if after.tzinfo is not None:
        raise ValueError("Wymagany lokalny czas.")

    advance = timedelta(
        minutes=schedule["reminder_minutes"]
    )

    occurrence = next_occurrence(
        schedule, after + advance
    )

    if occurrence is None:
        return None

    return occurrence - advance

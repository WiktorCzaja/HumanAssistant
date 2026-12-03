from datetime import date, datetime
from collections import Counter

from modules.care_profile_repository import get_profile
from modules.care_task_repository import get_tasks
from modules.care_schedule_repository import get_daily_schedule
from modules.care_history_repository import get_history
from modules.care_contact_repository import get_contacts
from modules.care_note_repository import get_notes


CARE_REPORT_TYPES = {
    "daily": "Raport dzienny opieki",
    "periodic": "Raport okresowy opieki",
    "complete": "Raport kompleksowy opieki"
}


def normalize_date(value):

    if type(value) is date:
        return value

    if isinstance(value, str):
        return date.fromisoformat(value)

    raise ValueError("Nieprawidlowa data raportu.")


def calculate_statistics(history):

    counts = Counter(
        entry["status"] for entry in history
    )

    total = len(history)
    completed = counts["completed"]

    return {
        "total": total,
        "completed": completed,
        "partial": counts["partial"],
        "skipped": counts["skipped"],
        "not_completed": counts["not_completed"],
        "duration_minutes": sum(
            entry["duration_minutes"]
            for entry in history
        ),
        "completion_percent": (
            round(completed * 100 / total, 1)
            if total else 0.0
        )
    }


def get_care_report_data(
    profile_id,
    master_key,
    report_type,
    start_date,
    end_date=None
):

    if report_type not in CARE_REPORT_TYPES:
        raise ValueError("Nieprawidlowy rodzaj raportu.")

    start = normalize_date(start_date)

    end = (
        normalize_date(end_date)
        if end_date is not None
        else start
    )

    if end < start:
        raise ValueError("Nieprawidlowy zakres dat.")

    if report_type == "daily" and start != end:
        raise ValueError(
            "Raport dzienny obejmuje jeden dzien."
        )

    profile = get_profile(profile_id, master_key)

    if profile is None:
        raise ValueError("Nie znaleziono podopiecznego.")

    history = get_history(
        profile_id,
        master_key,
        start_date=start,
        end_date=end,
        date_basis="scheduled"
    )

    result = {
        "report_type": report_type,
        "title": CARE_REPORT_TYPES[report_type],
        "generated_at": datetime.now().isoformat(
            timespec="seconds"
        ),
        "start_date": start.isoformat(),
        "end_date": end.isoformat(),
        "profile": profile,
        "history": history,
        "statistics": calculate_statistics(history),
        "schedule": [],
        "tasks": [],
        "contacts": [],
        "notes": []
    }

    if report_type == "daily":

        result["schedule"] = get_daily_schedule(
            profile_id,
            master_key,
            start
        )

    if report_type == "complete":

        result["tasks"] = get_tasks(
            profile_id,
            master_key,
            include_inactive=True
        )

        result["contacts"] = get_contacts(
            profile_id,
            master_key
        )

        notes = get_notes(
            profile_id,
            master_key
        )

        result["notes"] = [
            note for note in notes
            if start.isoformat()
            <= note["note_date"]
            <= end.isoformat()
        ]

    return result

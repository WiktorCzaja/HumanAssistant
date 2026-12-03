from datetime import datetime

from modules.care_profile import validate_text


CARE_HISTORY_STATUSES = {
    "completed": "Wykonana",
    "partial": "Częściowo wykonana",
    "skipped": "Pominięta",
    "not_completed": "Niewykonana"
}


def validate_history(
    status,
    scheduled_at="",
    recorded_at=None,
    duration_minutes=0,
    caregiver="",
    notes=""
):

    if status not in CARE_HISTORY_STATUSES:
        raise ValueError("Nieprawidlowy status.")

    if recorded_at is None:
        recorded_at = datetime.now().isoformat(
            timespec="seconds"
        )

    recorded = datetime.fromisoformat(recorded_at)

    if recorded.tzinfo is not None:
        raise ValueError("Wymagany czas lokalny.")

    if recorded > datetime.now():
        raise ValueError("Data zapisu jest przyszla.")

    if scheduled_at:

        scheduled = datetime.fromisoformat(
            scheduled_at
        )

        if scheduled.tzinfo is not None:
            raise ValueError("Wymagany czas lokalny.")

        scheduled_at = scheduled.isoformat(
            timespec="seconds"
        )

    if type(duration_minutes) is not int:
        raise ValueError("Nieprawidlowy czas trwania.")

    if not 0 <= duration_minutes <= 1440:
        raise ValueError("Czas poza zakresem.")

    return {
        "status": status,
        "scheduled_at": scheduled_at,
        "recorded_at": recorded.isoformat(
            timespec="seconds"
        ),
        "duration_minutes": duration_minutes,
        "caregiver": validate_text(
            caregiver, "Opiekun", 200
        ),
        "notes": validate_text(
            notes, "Uwagi", 10000
        )
    }

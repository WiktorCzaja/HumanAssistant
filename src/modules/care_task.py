from modules.care_profile import validate_text


CARE_TASK_CATEGORIES = {
    "hygiene": "Higiena",
    "meals": "Posiłki",
    "hydration": "Nawodnienie",
    "medication": "Leki",
    "dressing": "Ubieranie",
    "health": "Zdrowie",
    "rehabilitation": "Rehabilitacja",
    "activity": "Aktywność",
    "appointments": "Wizyty",
    "rest": "Odpoczynek",
    "other": "Inne"
}


def validate_task(
    name,
    category="other",
    description="",
    duration_minutes=0,
    assistance="partial",
    active=True
):

    name = validate_text(
        name, "Nazwa czynnosci", 200, True
    )

    if category not in CARE_TASK_CATEGORIES:
        raise ValueError("Nieprawidlowa kategoria.")

    description = validate_text(
        description, "Opis czynnosci", 10000
    )

    if type(duration_minutes) is not int:
        raise ValueError("Nieprawidlowy czas trwania.")

    if not 0 <= duration_minutes <= 1440:
        raise ValueError("Czas poza zakresem.")

    if assistance not in CARE_ASSISTANCE_LEVELS:
        raise ValueError("Nieprawidlowy zakres pomocy.")

    if not isinstance(active, bool):
        raise ValueError("Nieprawidlowy status.")

    return {
        "name": name,
        "category": category,
        "description": description,
        "duration_minutes": duration_minutes,
        "assistance": assistance,
        "active": active
    }


CARE_ASSISTANCE_LEVELS = {
    "independent": "Samodzielnie",
    "supervision": "Pod nadzorem",
    "partial": "Pomoc częściowa",
    "full": "Pomoc całkowita"
}

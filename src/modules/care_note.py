from datetime import date

from modules.care_profile import validate_text


CARE_NOTE_CATEGORIES = {
    "general": "Ogólne",
    "health": "Zdrowie",
    "behavior": "Zachowanie",
    "nutrition": "Odżywianie",
    "sleep": "Sen",
    "medication": "Leki",
    "appointments": "Wizyty",
    "official": "Sprawy urzędowe",
    "other": "Inne"
}


def validate_note(
    title,
    content,
    category="general",
    note_date=None,
    important=False,
    active=True
):

    if category not in CARE_NOTE_CATEGORIES:
        raise ValueError("Nieprawidlowa kategoria.")

    if note_date is None:
        note_date = date.today().isoformat()

    parsed = date.fromisoformat(note_date)

    if parsed > date.today():
        raise ValueError("Data notatki jest przyszla.")

    if type(important) is not bool:
        raise ValueError("Nieprawidlowa waznosc.")

    if type(active) is not bool:
        raise ValueError("Nieprawidlowy status.")

    return {
        "title": validate_text(
            title, "Tytul", 200, True
        ),
        "content": validate_text(
            content, "Tresc", 30000, True
        ),
        "category": category,
        "note_date": parsed.isoformat(),
        "important": important,
        "active": active
    }

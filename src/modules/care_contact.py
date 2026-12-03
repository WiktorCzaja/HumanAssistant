from modules.care_profile import validate_text


CARE_CONTACT_TYPES = {
    "doctor": "Lekarz",
    "nurse": "Pielęgniarka",
    "caregiver": "Opiekun",
    "family": "Rodzina",
    "physiotherapist": "Fizjoterapeuta",
    "social_worker": "Pracownik socjalny",
    "institution": "Instytucja",
    "other": "Inne"
}


def validate_contact(
    name,
    category="other",
    specialization="",
    institution="",
    phone="",
    email="",
    address="",
    notes="",
    important=False,
    active=True
):

    if category not in CARE_CONTACT_TYPES:
        raise ValueError("Nieprawidlowa kategoria.")

    if type(important) is not bool:
        raise ValueError("Nieprawidlowa waznosc.")

    if type(active) is not bool:
        raise ValueError("Nieprawidlowy status.")

    return {
        "name": validate_text(
            name, "Nazwa kontaktu", 200, True
        ),
        "category": category,
        "specialization": validate_text(
            specialization, "Specjalizacja", 200
        ),
        "institution": validate_text(
            institution, "Instytucja", 300
        ),
        "phone": validate_text(
            phone, "Telefon", 100
        ),
        "email": validate_text(
            email, "Email", 254
        ),
        "address": validate_text(
            address, "Adres", 500
        ),
        "notes": validate_text(
            notes, "Uwagi", 10000
        ),
        "important": important,
        "active": active
    }

from datetime import date


DISABILITY_LEVELS = {
    "unspecified": "Nie podano",
    "none": "Brak",
    "mild": "Lekki",
    "moderate": "Umiarkowany",
    "severe": "Znaczny"
}


def validate_text(value, field, limit, required=False):

    if not isinstance(value, str):
        raise ValueError(f"Nieprawidlowe pole: {field}")

    value = value.strip()

    if required and not value:
        raise ValueError(f"Wymagane pole: {field}")

    if len(value) > limit:
        raise ValueError(f"Za dlugie pole: {field}")

    if any(
        ord(char) < 32 and char not in "\n\r\t"
        for char in value
    ):
        raise ValueError(f"Niedozwolone znaki: {field}")

    return value


def validate_profile(
    name,
    birth_date="",
    address="",
    phone="",
    disability="unspecified",
    health_information="",
    care_requirements="",
    notes="",
    active=True
):

    name = validate_text(
        name, "Imie i nazwisko", 200, True
    )

    birth_date = validate_text(
        birth_date, "Data urodzenia", 10
    )

    if birth_date:

        parsed = date.fromisoformat(birth_date)

        if parsed > date.today():
            raise ValueError(
                "Data urodzenia nie moze byc przyszla."
            )

        birth_date = parsed.isoformat()

    if disability not in DISABILITY_LEVELS:
        raise ValueError(
            "Nieprawidlowy stopien niepelnosprawnosci."
        )

    if not isinstance(active, bool):
        raise ValueError("Nieprawidlowy status profilu.")

    return {
        "name": name,
        "birth_date": birth_date,
        "address": validate_text(
            address, "Adres", 500
        ),
        "phone": validate_text(
            phone, "Telefon", 50
        ),
        "disability": disability,
        "health_information": validate_text(
            health_information, "Informacje zdrowotne", 20000
        ),
        "care_requirements": validate_text(
            care_requirements, "Zakres opieki", 20000
        ),
        "notes": validate_text(
            notes, "Uwagi", 20000
        ),
        "active": active
    }

from datetime import date
from pathlib import Path

from modules.document_security_config import (
    ALLOWED_EXTENSIONS
)


DOCUMENT_CATEGORIES = {
    "medical": "Dokumentacja medyczna",
    "results": "Wyniki badań",
    "prescriptions": "Recepty",
    "referrals": "Skierowania",
    "certificates": "Orzeczenia",
    "official": "Dokumenty urzędowe",
    "personal": "Dokumenty osobiste",
    "other": "Inne"
}


def validate_metadata(
    title,
    category,
    document_date,
    original_filename,
    description=""
):

    title = title.strip()
    description = description.strip()

    if not title or len(title) > 200:
        raise ValueError(
            "Nazwa dokumentu musi zawierać od 1 do 200 znaków."
        )

    if category not in DOCUMENT_CATEGORIES:
        raise ValueError("Nieznana kategoria dokumentu.")

    try:
        document_date = date.fromisoformat(
            document_date
        ).isoformat()
    except (ValueError, TypeError):
        raise ValueError(
            "Nieprawidłowa data dokumentu."
        ) from None

    if len(description) > 10000:
        raise ValueError(
            "Opis może zawierać maksymalnie 10000 znaków."
        )

    if (
        not original_filename
        or len(original_filename) > 255
        or "/" in original_filename
        or "\\" in original_filename
        or any(ord(char) < 32 for char in original_filename)
    ):
        raise ValueError("Nieprawidłowa nazwa pliku.")

    extension = Path(original_filename).suffix.lower()

    if extension not in ALLOWED_EXTENSIONS:
        raise ValueError(
            "Nieobsługiwany format dokumentu."
        )

    return {
        "title": title,
        "category": category,
        "document_date": document_date,
        "original_filename": original_filename,
        "description": description,
        "extension": extension
    }

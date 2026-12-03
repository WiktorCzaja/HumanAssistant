import json
from uuid import UUID

from modules.document_crypto import (
    encrypt_data,
    decrypt_data
)


CARE_RECORD_TYPES = frozenset((
    "profile",
    "task",
    "schedule",
    "history",
    "contact",
    "note"
))

MAX_RECORD_SIZE = 256 * 1024


def validate_id(value):

    if not isinstance(value, str):
        raise ValueError("Nieprawidlowy identyfikator.")

    if UUID(value).hex != value:
        raise ValueError("Nieprawidlowy identyfikator.")

    return value


def care_context(record_type, record_id, profile_id):

    if record_type not in CARE_RECORD_TYPES:
        raise ValueError("Nieprawidlowy typ rekordu.")

    validate_id(record_id)
    validate_id(profile_id)

    if record_type == "profile" and record_id != profile_id:
        raise ValueError("Nieprawidlowy identyfikator profilu.")

    return (
        f"care-v1:{record_type}:{record_id}:{profile_id}"
    ).encode("ascii")


def encrypt_care_record(
    record_type,
    record_id,
    profile_id,
    data,
    master_key
):

    if not isinstance(data, dict):
        raise ValueError("Nieprawidlowe dane rekordu.")

    raw = json.dumps(
        data,
        ensure_ascii=False,
        allow_nan=False
    ).encode("utf-8")

    if len(raw) > MAX_RECORD_SIZE:
        raise ValueError("Przekroczono limit danych.")

    return encrypt_data(
        raw,
        master_key,
        care_context(
            record_type,
            record_id,
            profile_id
        )
    )


def decrypt_care_record(
    record_type,
    record_id,
    profile_id,
    encrypted,
    master_key
):

    if not isinstance(encrypted, bytes):
        raise ValueError("Nieprawidlowy format danych.")

    if len(encrypted) > MAX_RECORD_SIZE + 34:
        raise ValueError("Przekroczono limit danych.")

    raw = decrypt_data(
        encrypted,
        master_key,
        care_context(
            record_type,
            record_id,
            profile_id
        )
    )

    data = json.loads(raw.decode("utf-8"))

    if not isinstance(data, dict):
        raise ValueError("Nieprawidlowe dane rekordu.")

    return data

from modules.care_reminder_control import disable_care_reminders
from contextlib import closing
from uuid import uuid4

from modules.database import get_connection
from modules.document_repository import require_document_access

from modules.care_crypto import (
    validate_id,
    encrypt_care_record,
    decrypt_care_record
)

from modules.care_profile import validate_profile


def encode_profile(profile_id, data, master_key):

    return encrypt_care_record(
        "profile",
        profile_id,
        profile_id,
        data,
        master_key
    )


def decode_profile(profile_id, encrypted, master_key):

    data = decrypt_care_record(
        "profile",
        profile_id,
        profile_id,
        encrypted,
        master_key
    )

    data = validate_profile(**data)
    data["id"] = profile_id

    return data


def add_profile(master_key, **fields):

    data = validate_profile(**fields)
    profile_id = uuid4().hex

    with closing(get_connection()) as conn:
        with conn:

            conn.execute("BEGIN IMMEDIATE")

            require_document_access(conn, master_key)

            encrypted = encode_profile(
                profile_id, data, master_key
            )

            conn.execute("""
                INSERT INTO care_profiles (
                    id,
                    encrypted_data
                )
                VALUES (?, ?)
            """, (profile_id, encrypted))

    return profile_id


def get_profiles(master_key, include_inactive=False):

    with closing(get_connection()) as conn:

        conn.execute("BEGIN")

        require_document_access(conn, master_key)

        rows = conn.execute("""
            SELECT id, encrypted_data
            FROM care_profiles
        """).fetchall()

        profiles = [
            decode_profile(
                row["id"],
                row["encrypted_data"],
                master_key
            )
            for row in rows
        ]

    if not include_inactive:
        profiles = [
            item for item in profiles
            if item["active"]
        ]

    return sorted(
        profiles,
        key=lambda item: (
            item["name"].casefold(),
            item["id"]
        )
    )


def get_profile(profile_id, master_key):

    validate_id(profile_id)

    with closing(get_connection()) as conn:

        conn.execute("BEGIN")

        require_document_access(conn, master_key)

        row = conn.execute("""
            SELECT encrypted_data
            FROM care_profiles
            WHERE id = ?
        """, (profile_id,)).fetchone()

        if row is None:
            return None

        return decode_profile(
            profile_id,
            row["encrypted_data"],
            master_key
        )


def update_profile(profile_id, master_key, **fields):

    validate_id(profile_id)

    with closing(get_connection()) as conn:
        with conn:

            conn.execute("BEGIN IMMEDIATE")

            require_document_access(conn, master_key)

            row = conn.execute("""
                SELECT encrypted_data
                FROM care_profiles
                WHERE id = ?
            """, (profile_id,)).fetchone()

            if row is None:
                return False

            data = decode_profile(
                profile_id,
                row["encrypted_data"],
                master_key
            )

            data.pop("id")
            data.update(fields)

            data = validate_profile(**data)

            encrypted = encode_profile(
                profile_id, data, master_key
            )

            cursor = conn.execute("""
                UPDATE care_profiles
                SET encrypted_data = ?
                WHERE id = ?
            """, (encrypted, profile_id))

            if not data["active"]:
                disable_care_reminders(
                    conn, profile_id, master_key
                )

            return cursor.rowcount == 1


def set_profile_active(
    profile_id,
    master_key,
    active
):

    if not isinstance(active, bool):
        raise ValueError(
            "Nieprawidlowy status profilu."
        )

    return update_profile(
        profile_id,
        master_key,
        active=active
    )

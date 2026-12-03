from contextlib import closing
from uuid import uuid4

from modules.database import get_connection
from modules.document_repository import require_document_access

from modules.care_crypto import (
    validate_id,
    encrypt_care_record,
    decrypt_care_record
)

from modules.care_task_repository import require_profile
from modules.care_contact import validate_contact
from modules.care_note import validate_note


ENTRY_TYPES = {
    "contact": ("care_contacts", validate_contact),
    "note": ("care_notes", validate_note)
}


def entry_config(kind):

    if kind not in ENTRY_TYPES:
        raise ValueError("Nieprawidlowy typ wpisu.")

    return ENTRY_TYPES[kind]


def decode_entry(kind, row, master_key):

    table, validator = entry_config(kind)

    data = decrypt_care_record(
        kind,
        row["id"],
        row["profile_id"],
        row["encrypted_data"],
        master_key
    )

    data = validator(**data)
    data["id"] = row["id"]
    data["profile_id"] = row["profile_id"]

    return data


def add_entry(kind, profile_id, master_key, **fields):

    table, validator = entry_config(kind)

    data = validator(**fields)
    entry_id = uuid4().hex

    with closing(get_connection()) as conn:
        with conn:

            conn.execute("BEGIN IMMEDIATE")

            require_document_access(conn, master_key)

            profile = require_profile(
                conn, profile_id, master_key
            )

            if not profile["active"]:
                raise ValueError("Profil jest archiwalny.")

            encrypted = encrypt_care_record(
                kind,
                entry_id,
                profile_id,
                data,
                master_key
            )

            conn.execute(f"""
                INSERT INTO {table} (
                    id, profile_id, encrypted_data
                )
                VALUES (?, ?, ?)
            """, (
                entry_id,
                profile_id,
                encrypted
            ))

    return entry_id


def get_entries(
    kind, profile_id, master_key,
    include_inactive=False
):

    table, validator = entry_config(kind)

    with closing(get_connection()) as conn:

        conn.execute("BEGIN")

        require_document_access(conn, master_key)
        require_profile(conn, profile_id, master_key)

        rows = conn.execute(f"""
            SELECT *
            FROM {table}
            WHERE profile_id = ?
        """, (profile_id,)).fetchall()

        result = [
            decode_entry(kind, row, master_key)
            for row in rows
        ]

    if not include_inactive:
        result = [
            item for item in result
            if item["active"]
        ]

    if kind == "contact":

        return sorted(
            result,
            key=lambda item: (
                not item["important"],
                item["name"].casefold(),
                item["id"]
            )
        )

    return sorted(
        result,
        key=lambda item: (
            item["important"],
            item["note_date"],
            item["id"]
        ),
        reverse=True
    )


def get_entry(kind, profile_id, entry_id, master_key):

    table, validator = entry_config(kind)

    validate_id(entry_id)

    with closing(get_connection()) as conn:

        conn.execute("BEGIN")

        require_document_access(conn, master_key)
        require_profile(conn, profile_id, master_key)

        row = conn.execute(f"""
            SELECT *
            FROM {table}
            WHERE id = ? AND profile_id = ?
        """, (entry_id, profile_id)).fetchone()

        if row is None:
            return None

        return decode_entry(kind, row, master_key)


def update_entry(
    kind, profile_id, entry_id,
    master_key, **fields
):

    table, validator = entry_config(kind)

    validate_id(entry_id)

    with closing(get_connection()) as conn:
        with conn:

            conn.execute("BEGIN IMMEDIATE")

            require_document_access(conn, master_key)

            profile = require_profile(
                conn, profile_id, master_key
            )

            if not profile["active"]:
                raise ValueError("Profil jest archiwalny.")

            row = conn.execute(f"""
                SELECT *
                FROM {table}
                WHERE id = ? AND profile_id = ?
            """, (entry_id, profile_id)).fetchone()

            if row is None:
                return False

            data = decode_entry(kind, row, master_key)

            data.pop("id")
            data.pop("profile_id")

            data.update(fields)
            data = validator(**data)

            encrypted = encrypt_care_record(
                kind,
                entry_id,
                profile_id,
                data,
                master_key
            )

            cursor = conn.execute(f"""
                UPDATE {table}
                SET encrypted_data = ?
                WHERE id = ? AND profile_id = ?
            """, (
                encrypted,
                entry_id,
                profile_id
            ))

            return cursor.rowcount == 1

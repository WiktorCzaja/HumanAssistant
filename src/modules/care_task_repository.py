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

from modules.care_profile_repository import decode_profile
from modules.care_task import validate_task


def require_profile(conn, profile_id, master_key):

    validate_id(profile_id)

    row = conn.execute("""
        SELECT encrypted_data
        FROM care_profiles
        WHERE id = ?
    """, (profile_id,)).fetchone()

    if row is None:
        raise ValueError("Profil nie istnieje.")

    return decode_profile(
        profile_id,
        row["encrypted_data"],
        master_key
    )


def encode_task(task_id, profile_id, data, master_key):

    return encrypt_care_record(
        "task",
        task_id,
        profile_id,
        data,
        master_key
    )


def decode_task(task_id, profile_id, encrypted, master_key):

    data = decrypt_care_record(
        "task",
        task_id,
        profile_id,
        encrypted,
        master_key
    )

    data = validate_task(**data)
    data["id"] = task_id
    data["profile_id"] = profile_id

    return data


def add_task(profile_id, master_key, **fields):

    data = validate_task(**fields)
    task_id = uuid4().hex

    with closing(get_connection()) as conn:
        with conn:

            conn.execute("BEGIN IMMEDIATE")

            require_document_access(conn, master_key)

            profile = require_profile(
                conn, profile_id, master_key
            )

            if not profile["active"]:
                raise ValueError("Profil jest archiwalny.")

            encrypted = encode_task(
                task_id, profile_id, data, master_key
            )

            conn.execute("""
                INSERT INTO care_tasks (
                    id,
                    profile_id,
                    encrypted_data
                )
                VALUES (?, ?, ?)
            """, (task_id, profile_id, encrypted))

    return task_id


def get_tasks(
    profile_id,
    master_key,
    include_inactive=False
):

    with closing(get_connection()) as conn:

        conn.execute("BEGIN")

        require_document_access(conn, master_key)
        require_profile(conn, profile_id, master_key)

        rows = conn.execute("""
            SELECT id, encrypted_data
            FROM care_tasks
            WHERE profile_id = ?
        """, (profile_id,)).fetchall()

        tasks = [
            decode_task(
                row["id"],
                profile_id,
                row["encrypted_data"],
                master_key
            )
            for row in rows
        ]

    if not include_inactive:
        tasks = [
            task for task in tasks
            if task["active"]
        ]

    return sorted(
        tasks,
        key=lambda task: (
            task["name"].casefold(),
            task["id"]
        )
    )


def get_task(profile_id, task_id, master_key):

    validate_id(task_id)

    with closing(get_connection()) as conn:

        conn.execute("BEGIN")

        require_document_access(conn, master_key)
        require_profile(conn, profile_id, master_key)

        row = conn.execute("""
            SELECT encrypted_data
            FROM care_tasks
            WHERE id = ? AND profile_id = ?
        """, (task_id, profile_id)).fetchone()

        if row is None:
            return None

        return decode_task(
            task_id,
            profile_id,
            row["encrypted_data"],
            master_key
        )


def update_task(
    profile_id,
    task_id,
    master_key,
    **fields
):

    validate_id(task_id)

    with closing(get_connection()) as conn:
        with conn:

            conn.execute("BEGIN IMMEDIATE")

            require_document_access(conn, master_key)

            profile = require_profile(
                conn, profile_id, master_key
            )

            if not profile["active"]:
                raise ValueError("Profil jest archiwalny.")

            row = conn.execute("""
                SELECT encrypted_data
                FROM care_tasks
                WHERE id = ? AND profile_id = ?
            """, (task_id, profile_id)).fetchone()

            if row is None:
                return False

            data = decode_task(
                task_id,
                profile_id,
                row["encrypted_data"],
                master_key
            )

            data.pop("id")
            data.pop("profile_id")
            data.update(fields)

            data = validate_task(**data)

            encrypted = encode_task(
                task_id, profile_id, data, master_key
            )

            cursor = conn.execute("""
                UPDATE care_tasks
                SET encrypted_data = ?
                WHERE id = ? AND profile_id = ?
            """, (encrypted, task_id, profile_id))

            if not data["active"]:
                disable_care_reminders(
                    conn, profile_id, master_key,
                    task_id=task_id
                )

            return cursor.rowcount == 1


def set_task_active(
    profile_id,
    task_id,
    master_key,
    active
):

    if not isinstance(active, bool):
        raise ValueError("Nieprawidlowy status.")

    return update_task(
        profile_id,
        task_id,
        master_key,
        active=active
    )

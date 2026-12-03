from contextlib import closing
from datetime import date
from uuid import uuid4

from modules.database import get_connection
from modules.document_repository import require_document_access

from modules.care_crypto import (
    validate_id,
    encrypt_care_record,
    decrypt_care_record
)

from modules.care_task_repository import (
    require_profile,
    decode_task
)

from modules.care_schedule import validate_schedule
from modules.care_schedule_dates import (
    next_reminder,
    occurs_on
)


def require_task(conn, profile_id, task_id, master_key):

    validate_id(task_id)

    row = conn.execute("""
        SELECT encrypted_data
        FROM care_tasks
        WHERE id = ? AND profile_id = ?
    """, (task_id, profile_id)).fetchone()

    if row is None:
        raise ValueError("Czynnosc nie istnieje.")

    return decode_task(
        task_id,
        profile_id,
        row["encrypted_data"],
        master_key
    )


def encode_schedule(
    schedule_id, profile_id, task_id,
    data, master_key
):

    payload = dict(data)
    payload["task_id"] = task_id

    return encrypt_care_record(
        "schedule",
        schedule_id,
        profile_id,
        payload,
        master_key
    )


def decode_schedule(row, master_key):

    data = decrypt_care_record(
        "schedule",
        row["id"],
        row["profile_id"],
        row["encrypted_data"],
        master_key
    )

    if data.pop("task_id") != row["task_id"]:
        raise ValueError("Niezgodne powiazanie czynnosci.")

    data = validate_schedule(**data)

    data["id"] = row["id"]
    data["profile_id"] = row["profile_id"]
    data["task_id"] = row["task_id"]

    data["reminder_enabled"] = (
        data["reminder_enabled"]
        and bool(row["reminder_enabled"])
    )

    return data


def reminder_values(data):

    reminder = next_reminder(data)

    return (
        reminder.isoformat(timespec="seconds")
        if reminder else None,
        int(data["reminder_enabled"])
    )


def add_schedule(
    profile_id, task_id, master_key, **fields
):

    data = validate_schedule(**fields)
    schedule_id = uuid4().hex

    with closing(get_connection()) as conn:
        with conn:

            conn.execute("BEGIN IMMEDIATE")

            require_document_access(conn, master_key)

            profile = require_profile(
                conn, profile_id, master_key
            )

            task = require_task(
                conn, profile_id, task_id, master_key
            )

            if not profile["active"] or not task["active"]:
                raise ValueError("Profil lub czynnosc archiwalna.")

            encrypted = encode_schedule(
                schedule_id, profile_id, task_id,
                data, master_key
            )

            reminder_at, enabled = reminder_values(data)

            conn.execute("""
                INSERT INTO care_schedule (
                    id,
                    profile_id,
                    task_id,
                    encrypted_data,
                    next_reminder_at,
                    reminder_enabled
                )
                VALUES (?, ?, ?, ?, ?, ?)
            """, (
                schedule_id,
                profile_id,
                task_id,
                encrypted,
                reminder_at,
                enabled
            ))

    return schedule_id


def get_schedules(
    profile_id, master_key, include_inactive=False
):

    with closing(get_connection()) as conn:

        conn.execute("BEGIN")

        require_document_access(conn, master_key)

        profile = require_profile(
            conn, profile_id, master_key
        )

        rows = conn.execute("""
            SELECT *
            FROM care_schedule
            WHERE profile_id = ?
        """, (profile_id,)).fetchall()

        schedules = []

        for row in rows:

            data = decode_schedule(row, master_key)

            task = require_task(
                conn,
                profile_id,
                data["task_id"],
                master_key
            )

            data["task_name"] = task["name"]
            data["task_category"] = task["category"]
            data["task_active"] = task["active"]
            data["profile_active"] = profile["active"]

            if include_inactive or (
                data["active"]
                and task["active"]
                and profile["active"]
            ):
                schedules.append(data)

    return sorted(
        schedules,
        key=lambda item: (
            item["scheduled_time"],
            item["task_name"].casefold(),
            item["id"]
        )
    )


def get_schedule(profile_id, schedule_id, master_key):

    validate_id(schedule_id)

    with closing(get_connection()) as conn:

        conn.execute("BEGIN")

        require_document_access(conn, master_key)
        require_profile(conn, profile_id, master_key)

        row = conn.execute("""
            SELECT *
            FROM care_schedule
            WHERE id = ? AND profile_id = ?
        """, (schedule_id, profile_id)).fetchone()

        if row is None:
            return None

        return decode_schedule(row, master_key)


def update_schedule(
    profile_id, schedule_id, master_key, **fields
):

    validate_id(schedule_id)

    with closing(get_connection()) as conn:
        with conn:

            conn.execute("BEGIN IMMEDIATE")

            require_document_access(conn, master_key)

            profile = require_profile(
                conn, profile_id, master_key
            )

            row = conn.execute("""
                SELECT *
                FROM care_schedule
                WHERE id = ? AND profile_id = ?
            """, (schedule_id, profile_id)).fetchone()

            if row is None:
                return False

            data = decode_schedule(row, master_key)

            task_id = data.pop("task_id")
            data.pop("id")
            data.pop("profile_id")

            task = require_task(
                conn, profile_id, task_id, master_key
            )

            if not profile["active"] or not task["active"]:
                raise ValueError("Profil lub czynnosc archiwalna.")

            previous = dict(data)

            data.update(fields)
            data = validate_schedule(**data)

            timing_fields = (
                "start_date",
                "scheduled_time",
                "recurrence",
                "weekdays",
                "end_date"
            )

            if any(
                previous[field] != data[field]
                for field in timing_fields
            ):

                rows = conn.execute(
                    "SELECT * FROM care_history "
                    "WHERE profile_id = ? AND task_id = ?",
                    (profile_id, task_id)
                ).fetchall()

                for history_row in rows:

                    entry = decrypt_care_record(
                        "history",
                        history_row["id"],
                        profile_id,
                        history_row["encrypted_data"],
                        master_key
                    )

                    if entry.get("schedule_id") != schedule_id:
                        continue

                    fixed_fields = (
                        "start_date",
                        "scheduled_time",
                        "recurrence",
                        "weekdays"
                    )

                    if any(
                        previous[field] != data[field]
                        for field in fixed_fields
                    ):
                        raise ValueError(
                            "Harmonogram posiada historie. "
                            "Zakoncz dotychczasowy harmonogram "
                            "i utworz nowy termin."
                        )

                    recorded_day = date.fromisoformat(
                        entry["scheduled_at"][:10]
                    )

                    if (
                        data["end_date"]
                        and recorded_day > date.fromisoformat(
                            data["end_date"]
                        )
                    ):
                        raise ValueError(
                            "Data zakonczenia nie moze "
                            "wykluczac zapisanej historii."
                        )

            encrypted = encode_schedule(
                schedule_id, profile_id, task_id,
                data, master_key
            )

            reminder_at, enabled = reminder_values(data)

            cursor = conn.execute("""
                UPDATE care_schedule
                SET encrypted_data = ?,
                    next_reminder_at = ?,
                    reminder_enabled = ?
                WHERE id = ? AND profile_id = ?
            """, (
                encrypted,
                reminder_at,
                enabled,
                schedule_id,
                profile_id
            ))

            return cursor.rowcount == 1


def set_schedule_active(
    profile_id, schedule_id, master_key, active
):

    return update_schedule(
        profile_id,
        schedule_id,
        master_key,
        active=active
    )


def get_daily_schedule(profile_id, master_key, day):

    result = []

    for item in get_schedules(profile_id, master_key):

        schedule = {
            key: value
            for key, value in item.items()
            if key not in (
                "id",
                "profile_id",
                "task_id",
                "task_name",
                "task_category",
                "task_active",
                "profile_active"
            )
        }

        if occurs_on(schedule, day):
            result.append(item)

    return result

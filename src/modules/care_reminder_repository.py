from contextlib import closing
from datetime import datetime, timedelta

from modules.database import get_connection
from modules.document_repository import require_document_access

from modules.care_crypto import validate_id
from modules.care_task_repository import require_profile
from modules.care_schedule_repository import (
    decode_schedule,
    require_task
)

from modules.care_schedule_dates import next_reminder


def normalize_time(now=None):

    if now is None:
        now = datetime.now()

    if not isinstance(now, datetime):
        raise ValueError("Nieprawidlowy czas.")

    if now.tzinfo is not None:
        raise ValueError("Wymagany czas lokalny.")

    return now


def get_due_care_reminders(now=None):

    now = normalize_time(now)

    with closing(get_connection()) as conn:

        rows = conn.execute("""
            SELECT id, next_reminder_at
            FROM care_schedule
            WHERE reminder_enabled = 1
              AND next_reminder_at IS NOT NULL
              AND next_reminder_at <= ?
            ORDER BY next_reminder_at, id
        """, (
            now.isoformat(timespec="seconds"),
        )).fetchall()

    return [dict(row) for row in rows]


def acknowledge_care_reminder(
    schedule_id, expected_at, now=None
):

    validate_id(schedule_id)

    now = normalize_time(now)

    with closing(get_connection()) as conn:
        with conn:

            conn.execute("BEGIN IMMEDIATE")

            cursor = conn.execute("""
                UPDATE care_schedule
                SET next_reminder_at = NULL
                WHERE id = ?
                  AND reminder_enabled = 1
                  AND next_reminder_at = ?
                  AND next_reminder_at <= ?
            """, (
                schedule_id,
                expected_at,
                now.isoformat(timespec="seconds")
            ))

            return cursor.rowcount == 1


def refresh_care_reminders(master_key, now=None):

    now = normalize_time(now)
    updated = 0

    with closing(get_connection()) as conn:
        with conn:

            conn.execute("BEGIN IMMEDIATE")

            require_document_access(conn, master_key)

            rows = conn.execute("""
                SELECT *
                FROM care_schedule
            """).fetchall()

            for row in rows:

                data = decode_schedule(
                    row, master_key
                )

                profile = require_profile(
                    conn,
                    row["profile_id"],
                    master_key
                )

                task = require_task(
                    conn,
                    row["profile_id"],
                    row["task_id"],
                    master_key
                )

                enabled = (
                    data["reminder_enabled"]
                    and data["active"]
                    and profile["active"]
                    and task["active"]
                )

                if not enabled:

                    conn.execute("""
                        UPDATE care_schedule
                        SET reminder_enabled = 0,
                            next_reminder_at = NULL
                        WHERE id = ?
                    """, (row["id"],))

                    continue

                # Zachowanie oczekujacego przypomnienia.
                if row["next_reminder_at"] is not None:
                    continue

                schedule = {
                    name: value
                    for name, value in data.items()
                    if name not in (
                        "id",
                        "profile_id",
                        "task_id"
                    )
                }

                reminder = next_reminder(
                    schedule,
                    now + timedelta(seconds=1)
                )

                reminder_at = (
                    reminder.isoformat(timespec="seconds")
                    if reminder is not None
                    else None
                )

                conn.execute("""
                    UPDATE care_schedule
                    SET next_reminder_at = ?
                    WHERE id = ?
                """, (
                    reminder_at,
                    row["id"]
                ))

                updated += 1

    return updated

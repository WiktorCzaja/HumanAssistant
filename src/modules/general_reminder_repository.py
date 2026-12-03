from contextlib import closing
from modules.database import get_connection
from modules.reminder_repository import init_reminders


def init_general_reminders():
    init_reminders()

    with closing(get_connection()) as conn:
        with conn:
            conn.execute("BEGIN IMMEDIATE")

            conn.execute("""
                CREATE TABLE IF NOT EXISTS general_reminders (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    title TEXT NOT NULL,
                    description TEXT NOT NULL DEFAULT '',
                    category TEXT NOT NULL DEFAULT 'inne',
                    scheduled_date TEXT NOT NULL,
                    scheduled_time TEXT NOT NULL,
                    active INTEGER NOT NULL DEFAULT 1
                        CHECK(active IN (0, 1)),
                    status TEXT NOT NULL DEFAULT 'pending'
                        CHECK(status IN (
                            'pending',
                            'shown',
                            'snoozed',
                            'dismissed',
                            'completed'
                        )),
                    snoozed_until TEXT,
                    shown_at TEXT,
                    completed_at TEXT,
                    created_at TEXT NOT NULL
                        DEFAULT CURRENT_TIMESTAMP,
                    updated_at TEXT NOT NULL
                        DEFAULT CURRENT_TIMESTAMP
                )
            """)

            conn.execute("""
                CREATE INDEX IF NOT EXISTS
                idx_general_reminders_schedule
                ON general_reminders(
                    scheduled_date,
                    scheduled_time,
                    status
                )
            """)

            version = conn.execute(
                "PRAGMA user_version"
            ).fetchone()[0]

            if version < 5:
                conn.execute("PRAGMA user_version = 5")


        if [row[0] for row in conn.execute("PRAGMA integrity_check")] != ["ok"]:
            raise RuntimeError("Blad integralnosci bazy danych.")



if __name__ == "__main__":
    init_general_reminders()


def add_general_reminder(
    title,
    description,
    category,
    scheduled_date,
    scheduled_time
):
    from datetime import date, time

    title = title.strip()

    if not title:
        raise ValueError("Podaj tytul przypomnienia.")

    scheduled_date = date.fromisoformat(
        scheduled_date
    ).isoformat()

    scheduled_time = time.fromisoformat(
        scheduled_time
    ).strftime("%H:%M")

    with closing(get_connection()) as conn:
        with conn:
            cursor = conn.execute("""
                INSERT INTO general_reminders (
                    title,
                    description,
                    category,
                    scheduled_date,
                    scheduled_time
                ) VALUES (?, ?, ?, ?, ?)
            """, (
                title,
                description.strip(),
                category.strip() or "inne",
                scheduled_date,
                scheduled_time
            ))

            return cursor.lastrowid


def get_general_reminders():
    with closing(get_connection()) as conn:
        return [
            dict(row)
            for row in conn.execute("""
                SELECT *
                FROM general_reminders
                ORDER BY scheduled_date,
                         scheduled_time,
                         id
            """)
        ]


def get_general_reminder(reminder_id):
    with closing(get_connection()) as conn:
        row = conn.execute("""
            SELECT *
            FROM general_reminders
            WHERE id = ?
        """, (reminder_id,)).fetchone()

        return dict(row) if row else None


def update_general_reminder(
    reminder_id,
    title,
    description,
    category,
    scheduled_date,
    scheduled_time
):
    from datetime import date, time, datetime

    title = title.strip()

    if not title:
        raise ValueError("Podaj tytul przypomnienia.")

    scheduled_date = date.fromisoformat(
        scheduled_date
    ).isoformat()

    scheduled_time = time.fromisoformat(
        scheduled_time
    ).strftime("%H:%M")

    with closing(get_connection()) as conn:
        with conn:
            cursor = conn.execute("""
                UPDATE general_reminders
                SET title = ?,
                    description = ?,
                    category = ?,
                    scheduled_date = ?,
                    scheduled_time = ?,
                    active = 1,
                    status = 'pending',
                    snoozed_until = NULL,
                    shown_at = NULL,
                    completed_at = NULL,
                    updated_at = ?
                WHERE id = ?
            """, (
                title,
                description.strip(),
                category.strip() or "inne",
                scheduled_date,
                scheduled_time,
                datetime.now().isoformat(
                    timespec="seconds"
                ),
                reminder_id
            ))

            return cursor.rowcount == 1


def delete_general_reminder(reminder_id):
    with closing(get_connection()) as conn:
        with conn:
            cursor = conn.execute("""
                DELETE FROM general_reminders
                WHERE id = ?
            """, (reminder_id,))

            return cursor.rowcount == 1


def complete_general_reminder(reminder_id):
    from datetime import datetime

    now = datetime.now().isoformat(
        timespec="seconds"
    )

    with closing(get_connection()) as conn:
        with conn:
            cursor = conn.execute("""
                UPDATE general_reminders
                SET status = 'completed',
                    active = 0,
                    completed_at = ?,
                    snoozed_until = NULL,
                    updated_at = ?
                WHERE id = ?
                    AND status != 'completed'
            """, (now, now, reminder_id))

            return cursor.rowcount == 1


def restore_general_reminder(reminder_id):
    from datetime import datetime

    with closing(get_connection()) as conn:
        with conn:
            cursor = conn.execute("""
                UPDATE general_reminders
                SET status = 'pending',
                    active = 1,
                    completed_at = NULL,
                    shown_at = NULL,
                    snoozed_until = NULL,
                    updated_at = ?
                WHERE id = ?
                    AND status IN (
                        'completed', 'dismissed'
                    )
            """, (
                datetime.now().isoformat(
                    timespec="seconds"
                ),
                reminder_id
            ))

            return cursor.rowcount == 1


def get_due_general_reminders(now=None):
    from datetime import datetime

    if now is None:
        now = datetime.now()

    with closing(get_connection()) as conn:
        return [
            dict(row)
            for row in conn.execute("""
                SELECT *
                FROM general_reminders
                WHERE active = 1
                    AND (
                        scheduled_date < ?
                        OR (
                            scheduled_date = ?
                            AND scheduled_time <= ?
                        )
                    )
                    AND (
                        status IN ('pending', 'shown')
                        OR (
                            status = 'snoozed'
                            AND snoozed_until <= ?
                        )
                    )
                ORDER BY scheduled_date,
                         scheduled_time,
                         id
            """, (
                now.date().isoformat(),
                now.date().isoformat(),
                now.strftime("%H:%M"),
                now.isoformat(timespec="seconds")
            ))
        ]


def set_general_reminder_state(
    reminder_id,
    status,
    snoozed_until=None
):
    from datetime import datetime

    if status not in (
        "shown",
        "snoozed",
        "dismissed"
    ):
        raise ValueError("Nieprawidlowy status.")

    now = datetime.now().isoformat(
        timespec="seconds"
    )

    if status == "snoozed":
        if not isinstance(snoozed_until, datetime):
            raise ValueError(
                "Brak terminu odroczenia."
            )

        snoozed_until = snoozed_until.isoformat(
            timespec="seconds"
        )
    else:
        snoozed_until = None

    shown_at = now if status == "shown" else None
    active = 0 if status == "dismissed" else 1

    with closing(get_connection()) as conn:
        with conn:
            cursor = conn.execute("""
                UPDATE general_reminders
                SET status = ?,
                    active = ?,
                    snoozed_until = ?,
                    shown_at = COALESCE(?, shown_at),
                    updated_at = ?
                WHERE id = ?
                    AND active = 1
                    AND status != 'completed'
            """, (
                status,
                active,
                snoozed_until,
                shown_at,
                now,
                reminder_id
            ))

            return cursor.rowcount == 1

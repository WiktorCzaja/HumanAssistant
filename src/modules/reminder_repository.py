from contextlib import closing

from modules.database import get_connection
from modules.medication_history import init_history


def init_reminders():
    init_history()

    with closing(get_connection()) as conn:
        with conn:
            conn.execute("BEGIN IMMEDIATE")

            conn.execute("""
                CREATE TABLE IF NOT EXISTS medication_reminders (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    medication_id INTEGER NOT NULL,
                    scheduled_date TEXT NOT NULL,
                    scheduled_time TEXT NOT NULL,

                    status TEXT NOT NULL DEFAULT 'pending'
                        CHECK(status IN (
                            'pending',
                            'shown',
                            'snoozed',
                            'dismissed'
                        )),

                    shown_at TEXT,
                    snoozed_until TEXT,

                    updated_at TEXT NOT NULL
                        DEFAULT CURRENT_TIMESTAMP,

                    FOREIGN KEY(medication_id)
                        REFERENCES medications(id)
                        ON DELETE CASCADE,

                    UNIQUE(
                        medication_id,
                        scheduled_date,
                        scheduled_time
                    )
                )
            """)

            conn.execute("""
                CREATE INDEX IF NOT EXISTS
                idx_reminders_date_status
                ON medication_reminders(
                    scheduled_date,
                    status
                )
            """)

            version = conn.execute(
                "PRAGMA user_version"
            ).fetchone()[0]

            if version < 4:
                conn.execute(
                    "PRAGMA user_version = 4"
                )



        if [row[0] for row in conn.execute("PRAGMA integrity_check")] != ["ok"]:
            raise RuntimeError("Blad integralnosci bazy danych.")


if __name__ == "__main__":
    init_reminders()


def get_reminder_state(key):

    with closing(get_connection()) as conn:
        row = conn.execute("""
            SELECT *
            FROM medication_reminders
            WHERE medication_id = ?
                AND scheduled_date = ?
                AND scheduled_time = ?
        """, key).fetchone()

        return dict(row) if row else None


def save_reminder_state(
    key,
    status,
    snoozed_until=None
):

    from datetime import datetime

    if status not in (
        "pending",
        "shown",
        "snoozed",
        "dismissed"
    ):
        raise ValueError(
            "Nieprawidlowy stan przypomnienia."
        )

    if status == "snoozed":
        if not isinstance(snoozed_until, datetime):
            raise ValueError(
                "Brak prawidlowej daty odroczenia."
            )

        snoozed_until = snoozed_until.isoformat(
            timespec="seconds"
        )
    else:
        snoozed_until = None

    now = datetime.now().isoformat(
        timespec="seconds"
    )

    shown_at = now if status == "shown" else None

    with closing(get_connection()) as conn:
        with conn:
            conn.execute("""
                INSERT INTO medication_reminders (
                    medication_id,
                    scheduled_date,
                    scheduled_time,
                    status,
                    shown_at,
                    snoozed_until,
                    updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)

                ON CONFLICT (
                    medication_id,
                    scheduled_date,
                    scheduled_time
                )
                DO UPDATE SET
                    status = excluded.status,
                    shown_at = COALESCE(
                        excluded.shown_at,
                        medication_reminders.shown_at
                    ),
                    snoozed_until =
                        excluded.snoozed_until,
                    updated_at = excluded.updated_at
            """, (
                *key,
                status,
                shown_at,
                snoozed_until,
                now
            ))


def get_reminder_states(scheduled_date):

    with closing(get_connection()) as conn:
        return [
            dict(row)
            for row in conn.execute("""
                SELECT *
                FROM medication_reminders
                WHERE scheduled_date = ?
                ORDER BY scheduled_time
            """, (scheduled_date,))
        ]

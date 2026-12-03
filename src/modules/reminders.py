from datetime import datetime
from contextlib import closing

from modules.database import get_connection


def get_due_reminders(now=None):

    if now is None:
        now = datetime.now()

    with closing(get_connection()) as conn:
        return conn.execute("""
            SELECT
                m.id AS medication_id,
                m.name,
                m.strength,
                m.strength_unit,
                m.dosage,
                s.time AS scheduled_time
            FROM medications AS m
            JOIN medication_schedule AS s
                ON s.medication_id = m.id
            WHERE m.active = 1
                AND m.reminder = 1
                AND s.weekday = ?
                AND s.time = ?
                AND NOT EXISTS (
                    SELECT 1
                    FROM medication_history AS h
                    WHERE h.medication_id = m.id
                        AND h.scheduled_date = ?
                        AND h.scheduled_time = s.time
                        AND h.cancelled_at IS NULL
                )
            ORDER BY s.time, m.name
        """, (
            now.weekday(),
            now.strftime("%H:%M"),
            now.date().isoformat()
        )).fetchall()


def get_pending_reminders(now=None):

    if now is None:
        now = datetime.now()

    with closing(get_connection()) as conn:
        return conn.execute("""
            SELECT
                m.id AS medication_id,
                m.name,
                m.strength,
                m.strength_unit,
                m.dosage,
                s.time AS scheduled_time,
                r.status AS reminder_status,
                r.snoozed_until

            FROM medications AS m

            JOIN medication_schedule AS s
                ON s.medication_id = m.id

            LEFT JOIN medication_reminders AS r
                ON r.medication_id = m.id
                AND r.scheduled_date = ?
                AND r.scheduled_time = s.time

            WHERE m.active = 1
                AND m.reminder = 1
                AND s.weekday = ?
                AND s.time <= ?

                AND (
                    r.status IS NULL
                    OR r.status IN ('pending', 'shown')
                    OR (
                        r.status = 'snoozed'
                        AND r.snoozed_until <= ?
                    )
                )

                AND NOT EXISTS (
                    SELECT 1
                    FROM medication_history AS h
                    WHERE h.medication_id = m.id
                        AND h.scheduled_date = ?
                        AND h.scheduled_time = s.time
                        AND h.cancelled_at IS NULL
                )

            ORDER BY s.time, m.name

        """, (
            now.date().isoformat(),
            now.weekday(),
            now.strftime("%H:%M"),
            now.isoformat(timespec="seconds"),
            now.date().isoformat()
        )).fetchall()

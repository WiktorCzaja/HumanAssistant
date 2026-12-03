from datetime import date, datetime
from contextlib import closing

from modules.database import get_connection


def get_today_medications():
    today = date.today()

    with closing(get_connection()) as conn:
        return conn.execute("""
            SELECT
                m.id AS medication_id,
                m.name,
                m.strength,
                m.strength_unit,
                m.dosage,
                s.time AS scheduled_time,
                h.confirmed_at,
                h.cancelled_at
            FROM medications AS m
            JOIN medication_schedule AS s
                ON s.medication_id = m.id
            LEFT JOIN medication_history AS h
                ON h.medication_id = m.id
                AND h.scheduled_date = ?
                AND h.scheduled_time = s.time
            WHERE m.active = 1
                AND s.weekday = ?
            ORDER BY s.time, m.name
        """, (
            today.isoformat(),
            today.weekday()
        )).fetchall()


def confirm_intake(medication_id, scheduled_time,
                   scheduled_date):

    today = date.today()

    if scheduled_date != today.isoformat():
        raise ValueError(
            "Data uległa zmianie. Odśwież harmonogram."
        )

    now = datetime.now().astimezone().isoformat(
        timespec="seconds"
    )

    with closing(get_connection()) as conn:
        with conn:
            conn.execute("BEGIN IMMEDIATE")

            med = conn.execute("""
                SELECT m.*
                FROM medications AS m
                JOIN medication_schedule AS s
                    ON s.medication_id = m.id
                WHERE m.id = ?
                    AND m.active = 1
                    AND s.weekday = ?
                    AND s.time = ?
            """, (
                medication_id,
                today.weekday(),
                scheduled_time
            )).fetchone()

            if med is None:
                raise ValueError(
                    "Nie znaleziono zaplanowanej dawki."
                )

            strength = (
                med["strength"] + " " +
                med["strength_unit"]
            ).strip()

            cursor = conn.execute("""
                INSERT INTO medication_history (
                    medication_id,
                    medication_name,
                    strength,
                    dosage,
                    scheduled_date,
                    scheduled_time,
                    confirmed_at,
                    cancelled_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, NULL)

                ON CONFLICT (
                    medication_id,
                    scheduled_date,
                    scheduled_time
                )
                DO UPDATE SET
                    medication_name =
                        excluded.medication_name,
                    strength = excluded.strength,
                    dosage = excluded.dosage,
                    confirmed_at = excluded.confirmed_at,
                    cancelled_at = NULL

                WHERE medication_history.cancelled_at
                    IS NOT NULL
            """, (
                medication_id,
                med["name"],
                strength,
                med["dosage"],
                scheduled_date,
                scheduled_time,
                now
            ))

            return cursor.rowcount == 1


def cancel_intake(medication_id, scheduled_time,
                  scheduled_date):

    if scheduled_date != date.today().isoformat():
        raise ValueError(
            "Data uległa zmianie. Odśwież harmonogram."
        )

    now = datetime.now().astimezone().isoformat(
        timespec="seconds"
    )

    with closing(get_connection()) as conn:
        with conn:
            cursor = conn.execute("""
                UPDATE medication_history
                SET cancelled_at = ?
                WHERE medication_id = ?
                    AND scheduled_date = ?
                    AND scheduled_time = ?
                    AND cancelled_at IS NULL
            """, (
                now,
                medication_id,
                scheduled_date,
                scheduled_time
            ))

            return cursor.rowcount == 1


def get_history(start_date, end_date):

    with closing(get_connection()) as conn:
        return conn.execute("""
            SELECT *
            FROM medication_history
            WHERE scheduled_date BETWEEN ? AND ?
            ORDER BY scheduled_date DESC,
                     scheduled_time DESC
        """, (
            start_date,
            end_date
        )).fetchall()

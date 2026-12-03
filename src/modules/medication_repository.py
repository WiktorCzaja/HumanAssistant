from contextlib import closing
from modules.database import get_connection


def save_medication(values, medication_id=None):

    days = sorted(set(values["days"]))
    times = sorted(set(values["times"]))

    if not days or not times:
        raise ValueError("Brak harmonogramu.")

    dosage = (
        values["dose_amount"] + " " +
        values["dose_unit"]
    )

    fields = (
        values["name"],
        dosage,
        times[0],
        values["notes"],
        values["strength"],
        values["strength_unit"],
        values["dose_amount"],
        values["dose_unit"],
        values["reminder"]
    )

    with closing(get_connection()) as conn:
        with conn:
            conn.execute("BEGIN IMMEDIATE")

            if medication_id is None:
                cursor = conn.execute("""
                    INSERT INTO medications (
                        name, dosage, time, notes,
                        strength, strength_unit,
                        dose_amount, dose_unit, reminder
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, fields)

                medication_id = cursor.lastrowid

            else:
                cursor = conn.execute("""
                    UPDATE medications
                    SET name = ?, dosage = ?,
                        time = ?, notes = ?,
                        strength = ?, strength_unit = ?,
                        dose_amount = ?, dose_unit = ?,
                        reminder = ?
                    WHERE id = ?
                """, (*fields, medication_id))

                if cursor.rowcount != 1:
                    raise ValueError("Nie znaleziono leku.")

                conn.execute("""
                    DELETE FROM medication_schedule
                    WHERE medication_id = ?
                """, (medication_id,))

            conn.executemany("""
                INSERT INTO medication_schedule
                (medication_id, weekday, time)
                VALUES (?, ?, ?)
            """, [
                (medication_id, day, hour)
                for day in days
                for hour in times
            ])

    return medication_id


def get_schedule(medication_id):
    with closing(get_connection()) as conn:
        return conn.execute("""
            SELECT weekday, time
            FROM medication_schedule
            WHERE medication_id = ?
            ORDER BY weekday, time
        """, (medication_id,)).fetchall()

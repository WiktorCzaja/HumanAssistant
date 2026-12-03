from contextlib import closing

from modules.database import get_connection
from modules.general_reminder_repository import init_general_reminders


def init_health():

    init_general_reminders()

    with closing(get_connection()) as conn:
        with conn:

            conn.execute("BEGIN IMMEDIATE")

            conn.execute("""
                CREATE TABLE IF NOT EXISTS health_measurements (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    measurement_type TEXT NOT NULL
                        CHECK(measurement_type IN (
                            'blood_pressure',
                            'pulse',
                            'glucose',
                            'weight',
                            'height',
                            'spo2',
                            'temperature'
                        )),
                    value REAL NOT NULL,
                    second_value REAL,
                    unit TEXT NOT NULL,
                    measured_at TEXT NOT NULL,
                    notes TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL
                        DEFAULT CURRENT_TIMESTAMP
                )
            """)

            conn.execute("""
                CREATE INDEX IF NOT EXISTS
                idx_health_measurements_type_date
                ON health_measurements(
                    measurement_type,
                    measured_at
                )
            """)

            conn.execute("""
                CREATE TABLE IF NOT EXISTS health_journal (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    entry_type TEXT NOT NULL
                        CHECK(entry_type IN (
                            'wellbeing',
                            'sleep',
                            'symptoms'
                        )),
                    entry_date TEXT NOT NULL,
                    rating INTEGER
                        CHECK(rating BETWEEN 1 AND 10),
                    duration_minutes INTEGER
                        CHECK(duration_minutes >= 0),
                    description TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL
                        DEFAULT CURRENT_TIMESTAMP
                )
            """)

            conn.execute("""
                CREATE INDEX IF NOT EXISTS
                idx_health_journal_date
                ON health_journal(entry_date, entry_type)
            """)

            version = conn.execute(
                "PRAGMA user_version"
            ).fetchone()[0]

            if version < 6:
                conn.execute("PRAGMA user_version = 6")



        if [row[0] for row in conn.execute("PRAGMA integrity_check")] != ["ok"]:
            raise RuntimeError("Blad integralnosci bazy danych.")


if __name__ == "__main__":
    init_health()


MEASUREMENT_UNITS = {
    "blood_pressure": ("mmHg",),
    "pulse": ("ud./min",),
    "glucose": ("mg/dl", "mmol/l"),
    "weight": ("kg",),
    "height": ("cm",),
    "spo2": ("%",),
    "temperature": ("°C",)
}


def validate_measurement(
    measurement_type,
    value,
    second_value,
    unit
):

    from math import isfinite

    if measurement_type not in MEASUREMENT_UNITS:
        raise ValueError("Nieznany rodzaj pomiaru.")

    if unit not in MEASUREMENT_UNITS[measurement_type]:
        raise ValueError("Nieprawidlowa jednostka.")

    value = float(value)

    if not isfinite(value) or value <= 0:
        raise ValueError("Nieprawidlowa wartosc pomiaru.")

    if measurement_type == "spo2" and value > 100:
        raise ValueError("Saturacja nie moze przekraczac 100%.")

    if measurement_type == "blood_pressure":

        if second_value is None:
            raise ValueError("Podaj cisnienie rozkurczowe.")

        second_value = float(second_value)

        if not isfinite(second_value) or second_value <= 0:
            raise ValueError("Nieprawidlowe cisnienie rozkurczowe.")

        if second_value >= value:
            raise ValueError(
                "Cisnienie skurczowe musi byc "
                "wyzsze od rozkurczowego."
            )

    elif second_value is not None:
        raise ValueError("Ten pomiar wymaga jednej wartosci.")

    return value, second_value


def prepare_measurement(
    measurement_type,
    value,
    second_value,
    unit,
    measured_at,
    notes=""
):

    from datetime import datetime

    value, second_value = validate_measurement(
        measurement_type,
        value,
        second_value,
        unit
    )

    measured_at = datetime.fromisoformat(
        measured_at
    ).isoformat(timespec="seconds")

    return (
        measurement_type,
        value,
        second_value,
        unit,
        measured_at,
        notes.strip()
    )


def add_measurement(
    measurement_type,
    value,
    second_value,
    unit,
    measured_at,
    notes=""
):

    values = prepare_measurement(
        measurement_type,
        value,
        second_value,
        unit,
        measured_at,
        notes
    )

    with closing(get_connection()) as conn:
        with conn:

            cursor = conn.execute("""
                INSERT INTO health_measurements (
                    measurement_type,
                    value,
                    second_value,
                    unit,
                    measured_at,
                    notes
                )
                VALUES (?, ?, ?, ?, ?, ?)
            """, values)

            return cursor.lastrowid


def get_measurements(measurement_type=None):

    with closing(get_connection()) as conn:

        if measurement_type is None:

            rows = conn.execute("""
                SELECT *
                FROM health_measurements
                ORDER BY measured_at DESC, id DESC
            """)

        else:

            if measurement_type not in MEASUREMENT_UNITS:
                raise ValueError("Nieznany rodzaj pomiaru.")

            rows = conn.execute("""
                SELECT *
                FROM health_measurements
                WHERE measurement_type = ?
                ORDER BY measured_at DESC, id DESC
            """, (measurement_type,))

        return [dict(row) for row in rows]


def get_measurement(measurement_id):

    with closing(get_connection()) as conn:

        row = conn.execute("""
            SELECT *
            FROM health_measurements
            WHERE id = ?
        """, (measurement_id,)).fetchone()

        return dict(row) if row else None


def update_measurement(
    measurement_id,
    measurement_type,
    value,
    second_value,
    unit,
    measured_at,
    notes=""
):

    values = prepare_measurement(
        measurement_type,
        value,
        second_value,
        unit,
        measured_at,
        notes
    )

    with closing(get_connection()) as conn:
        with conn:

            cursor = conn.execute("""
                UPDATE health_measurements
                SET measurement_type = ?,
                    value = ?,
                    second_value = ?,
                    unit = ?,
                    measured_at = ?,
                    notes = ?
                WHERE id = ?
            """, (*values, measurement_id))

            return cursor.rowcount == 1


def delete_measurement(measurement_id):

    with closing(get_connection()) as conn:
        with conn:

            cursor = conn.execute("""
                DELETE FROM health_measurements
                WHERE id = ?
            """, (measurement_id,))

            return cursor.rowcount == 1


def calculate_bmi(weight_kg, height_cm):

    from math import isfinite

    weight = float(weight_kg)
    height = float(height_cm)

    if not isfinite(weight) or weight <= 0:
        raise ValueError("Nieprawidlowa masa ciala.")

    if not isfinite(height) or height <= 0:
        raise ValueError("Nieprawidlowy wzrost.")

    try:
        bmi = weight / ((height / 100) ** 2)
    except (OverflowError, ZeroDivisionError):
        raise ValueError("Nieprawidlowe dane BMI.")

    if not isfinite(bmi) or bmi <= 0:
        raise ValueError("Nieprawidlowy wynik BMI.")

    return round(bmi, 2)


def get_latest_measurement(measurement_type):

    if measurement_type not in MEASUREMENT_UNITS:
        raise ValueError("Nieznany rodzaj pomiaru.")

    with closing(get_connection()) as conn:

        row = conn.execute("""
            SELECT *
            FROM health_measurements
            WHERE measurement_type = ?
            ORDER BY measured_at DESC, id DESC
            LIMIT 1
        """, (measurement_type,)).fetchone()

        return dict(row) if row else None


def get_bmi_summary():

    weight = get_latest_measurement("weight")
    height = get_latest_measurement("height")

    bmi = None

    if weight is not None and height is not None:
        bmi = calculate_bmi(
            weight["value"],
            height["value"]
        )

    return {
        "weight": weight,
        "height": height,
        "bmi": bmi
    }

from contextlib import closing
from datetime import date
from collections import defaultdict
from statistics import mean

from modules.database import get_connection


MEASUREMENT_LABELS = {
    "blood_pressure": "Ciśnienie tętnicze",
    "pulse": "Tętno",
    "glucose": "Glukoza",
    "weight": "Masa ciała",
    "height": "Wzrost",
    "spo2": "Saturacja",
    "temperature": "Temperatura"
}


def validate_date_range(start_date, end_date):

    start = date.fromisoformat(start_date)
    end = date.fromisoformat(end_date)

    if start > end:
        raise ValueError(
            "Data początkowa nie może być późniejsza "
            "od daty końcowej."
        )

    if end > date.today():
        raise ValueError(
            "Data końcowa nie może być przyszła."
        )

    return start.isoformat(), end.isoformat()


def calculate_statistics(values):

    if not values:
        return None

    return {
        "count": len(values),
        "minimum": round(min(values), 2),
        "average": round(mean(values), 2),
        "maximum": round(max(values), 2)
    }


def measurement_statistics(measurements):

    groups = defaultdict(list)

    for row in measurements:

        kind = row["measurement_type"]
        unit = row["unit"]

        if kind == "blood_pressure":

            groups[
                (kind, "Ciśnienie skurczowe", unit)
            ].append(row["value"])

            if row["second_value"] is not None:

                groups[
                    (kind, "Ciśnienie rozkurczowe", unit)
                ].append(row["second_value"])

        else:

            label = MEASUREMENT_LABELS.get(kind, kind)

            groups[
                (kind, label, unit)
            ].append(row["value"])

    result = []

    for (kind, label, unit), values in groups.items():

        result.append({
            "measurement_type": kind,
            "label": label,
            "unit": unit,
            **calculate_statistics(values)
        })

    return result


def get_report_data(start_date, end_date):

    start_date, end_date = validate_date_range(
        start_date,
        end_date
    )

    with closing(get_connection()) as conn:

        conn.execute("PRAGMA query_only = ON")
        conn.execute("BEGIN")

        measurements = [
            dict(row)
            for row in conn.execute("""
                SELECT *
                FROM health_measurements
                WHERE substr(measured_at, 1, 10)
                    BETWEEN ? AND ?
                ORDER BY measured_at, id
            """, (start_date, end_date))
        ]

        journal = [
            dict(row)
            for row in conn.execute("""
                SELECT *
                FROM health_journal
                WHERE entry_date BETWEEN ? AND ?
                ORDER BY entry_date, id
            """, (start_date, end_date))
        ]

        medications = [
            dict(row)
            for row in conn.execute("""
                SELECT *
                FROM medication_history
                WHERE scheduled_date BETWEEN ? AND ?
                ORDER BY scheduled_date,
                         scheduled_time, id
            """, (start_date, end_date))
        ]

    confirmed = sum(
        1 for row in medications
        if row["confirmed_at"] is not None
        and row["cancelled_at"] is None
    )

    cancelled = sum(
        1 for row in medications
        if row["cancelled_at"] is not None
    )

    return {
        "start_date": start_date,
        "end_date": end_date,
        "measurements": measurements,
        "measurement_statistics":
            measurement_statistics(measurements),
        "journal": journal,
        "medications": medications,
        "summary": {
            "measurement_count": len(measurements),
            "journal_count": len(journal),
            "medication_count": len(medications),
            "confirmed_count": confirmed,
            "cancelled_count": cancelled
        }
    }

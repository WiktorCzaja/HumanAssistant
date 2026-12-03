from contextlib import closing
from datetime import date

from modules.database import get_connection


JOURNAL_TYPES = {
    "wellbeing": "Samopoczucie",
    "sleep": "Sen",
    "symptoms": "Objawy"
}


def validate_entry(
    entry_type,
    entry_date,
    rating=None,
    duration_minutes=None,
    description=""
):

    if entry_type not in JOURNAL_TYPES:
        raise ValueError("Nieznany rodzaj wpisu.")

    entry_date = date.fromisoformat(
        entry_date
    ).isoformat()

    if entry_date > date.today().isoformat():
        raise ValueError("Data nie może być przyszła.")

    if rating is not None:

        if isinstance(rating, bool) or not isinstance(rating, int):
            raise ValueError("Ocena musi być liczbą całkowitą.")

        if not 1 <= rating <= 10:
            raise ValueError("Ocena musi wynosić od 1 do 10.")

    if duration_minutes is not None:

        if entry_type != "sleep":
            raise ValueError("Czas dotyczy tylko snu.")

        if isinstance(duration_minutes, bool) or not isinstance(
            duration_minutes, int
        ):
            raise ValueError("Czas musi być liczbą całkowitą.")

        if not 0 <= duration_minutes <= 1440:
            raise ValueError("Czas snu musi wynosić od 0 do 1440 minut.")

    description = description.strip()

    if len(description) > 10000:
        raise ValueError("Opis jest zbyt długi.")

    if entry_type == "symptoms" and not description:
        raise ValueError("Podaj opis objawów.")

    if entry_type == "wellbeing" and rating is None:
        raise ValueError("Podaj ocenę samopoczucia.")

    if entry_type == "sleep" and duration_minutes is None:
        raise ValueError("Podaj czas snu.")

    return (
        entry_type,
        entry_date,
        rating,
        duration_minutes,
        description
    )


def add_journal_entry(
    entry_type,
    entry_date,
    rating=None,
    duration_minutes=None,
    description=""
):

    values = validate_entry(
        entry_type,
        entry_date,
        rating,
        duration_minutes,
        description
    )

    with closing(get_connection()) as conn:
        with conn:

            cursor = conn.execute("""
                INSERT INTO health_journal (
                    entry_type,
                    entry_date,
                    rating,
                    duration_minutes,
                    description
                )
                VALUES (?, ?, ?, ?, ?)
            """, values)

            return cursor.lastrowid


def get_journal_entries(
    entry_type=None,
    start_date=None,
    end_date=None
):

    conditions = []
    params = []

    if entry_type is not None:

        if entry_type not in JOURNAL_TYPES:
            raise ValueError("Nieznany rodzaj wpisu.")

        conditions.append("entry_type = ?")
        params.append(entry_type)

    if start_date is not None:

        start_date = date.fromisoformat(
            start_date
        ).isoformat()

        conditions.append("entry_date >= ?")
        params.append(start_date)

    if end_date is not None:

        end_date = date.fromisoformat(
            end_date
        ).isoformat()

        conditions.append("entry_date <= ?")
        params.append(end_date)

    if start_date and end_date and start_date > end_date:
        raise ValueError("Nieprawidłowy zakres dat.")

    sql = "SELECT * FROM health_journal"

    if conditions:
        sql += " WHERE " + " AND ".join(conditions)

    sql += " ORDER BY entry_date DESC, id DESC"

    with closing(get_connection()) as conn:

        rows = conn.execute(sql, params)

        return [dict(row) for row in rows]


def get_journal_entry(entry_id):

    with closing(get_connection()) as conn:

        row = conn.execute("""
            SELECT *
            FROM health_journal
            WHERE id = ?
        """, (entry_id,)).fetchone()

        return dict(row) if row else None


def update_journal_entry(
    entry_id,
    entry_type,
    entry_date,
    rating=None,
    duration_minutes=None,
    description=""
):

    values = validate_entry(
        entry_type,
        entry_date,
        rating,
        duration_minutes,
        description
    )

    with closing(get_connection()) as conn:
        with conn:

            cursor = conn.execute("""
                UPDATE health_journal
                SET entry_type = ?,
                    entry_date = ?,
                    rating = ?,
                    duration_minutes = ?,
                    description = ?
                WHERE id = ?
            """, (*values, entry_id))

            return cursor.rowcount == 1


def delete_journal_entry(entry_id):

    with closing(get_connection()) as conn:
        with conn:

            cursor = conn.execute("""
                DELETE FROM health_journal
                WHERE id = ?
            """, (entry_id,))

            return cursor.rowcount == 1

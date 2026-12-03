from contextlib import closing
from datetime import date, datetime, time
from uuid import uuid4

from modules.database import get_connection
from modules.document_repository import require_document_access

from modules.care_crypto import (
    validate_id,
    encrypt_care_record,
    decrypt_care_record
)

from modules.care_task_repository import require_profile
from modules.care_schedule_repository import (
    require_task,
    decode_schedule
)

from modules.care_schedule_dates import occurs_on
from modules.care_history import validate_history


def encode_history(
    history_id, profile_id, task_id,
    data, master_key
):

    payload = dict(data)
    payload["task_id"] = task_id

    return encrypt_care_record(
        "history",
        history_id,
        profile_id,
        payload,
        master_key
    )


def decode_history(row, master_key):

    data = decrypt_care_record(
        "history",
        row["id"],
        row["profile_id"],
        row["encrypted_data"],
        master_key
    )

    if data.pop("task_id") != row["task_id"]:
        raise ValueError("Niezgodne powiazanie czynnosci.")

    task_name = data.pop("task_name")
    task_category = data.pop("task_category")

    schedule_id = data.pop("schedule_id", None)

    if schedule_id is not None:
        validate_id(schedule_id)

    data = validate_history(**data)

    if schedule_id is not None:

        if not data["scheduled_at"]:
            raise ValueError("Brak terminu harmonogramu.")

        data["schedule_id"] = schedule_id

    data["task_name"] = task_name
    data["task_category"] = task_category
    data["id"] = row["id"]
    data["profile_id"] = row["profile_id"]
    data["task_id"] = row["task_id"]

    return data


def add_history(
    profile_id, task_id, master_key, **fields
):

    data = validate_history(**fields)
    history_id = uuid4().hex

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
                raise ValueError(
                    "Profil lub czynnosc archiwalna."
                )

            data["task_name"] = task["name"]
            data["task_category"] = task["category"]

            encrypted = encode_history(
                history_id, profile_id, task_id,
                data, master_key
            )

            conn.execute("""
                INSERT INTO care_history (
                    id,
                    profile_id,
                    task_id,
                    encrypted_data
                )
                VALUES (?, ?, ?, ?)
            """, (
                history_id,
                profile_id,
                task_id,
                encrypted
            ))

    return history_id


def get_history(
    profile_id,
    master_key,
    start_date=None,
    end_date=None,
    task_id=None,
    status=None,
    date_basis="recorded"
):

    if date_basis not in ("recorded", "scheduled"):
        raise ValueError("Nieprawidlowy rodzaj daty.")

    if start_date is not None and type(start_date) is not date:
        raise ValueError("Nieprawidlowa data poczatkowa.")

    if end_date is not None and type(end_date) is not date:
        raise ValueError("Nieprawidlowa data koncowa.")

    if start_date and end_date and end_date < start_date:
        raise ValueError("Nieprawidlowy zakres dat.")

    if task_id is not None:
        validate_id(task_id)

    if status is not None:
        from modules.care_history import CARE_HISTORY_STATUSES

        if status not in CARE_HISTORY_STATUSES:
            raise ValueError("Nieprawidlowy status.")

    with closing(get_connection()) as conn:

        conn.execute("BEGIN")

        require_document_access(conn, master_key)
        require_profile(conn, profile_id, master_key)

        rows = conn.execute("""
            SELECT *
            FROM care_history
            WHERE profile_id = ?
        """, (profile_id,)).fetchall()

        result = []

        for row in rows:

            if task_id and row["task_id"] != task_id:
                continue

            data = decode_history(row, master_key)

            date_value = data["recorded_at"]

            if date_basis == "scheduled":
                date_value = (
                    data["scheduled_at"]
                    or data["recorded_at"]
                )

            day = date.fromisoformat(date_value[:10])

            if start_date and day < start_date:
                continue

            if end_date and day > end_date:
                continue

            if status and data["status"] != status:
                continue

            result.append(data)

    return sorted(
        result,
        key=lambda item: (
            (
                item["scheduled_at"]
                or item["recorded_at"]
            ) if date_basis == "scheduled"
            else item["recorded_at"],
            item["id"]
        ),
        reverse=True
    )


def get_history_entry(
    profile_id, history_id, master_key
):

    validate_id(history_id)

    with closing(get_connection()) as conn:

        conn.execute("BEGIN")

        require_document_access(conn, master_key)
        require_profile(conn, profile_id, master_key)

        row = conn.execute("""
            SELECT *
            FROM care_history
            WHERE id = ? AND profile_id = ?
        """, (history_id, profile_id)).fetchone()

        if row is None:
            return None

        return decode_history(row, master_key)


def update_history(
    profile_id, history_id, master_key, **fields
):

    validate_id(history_id)

    allowed = {
        "status",
        "duration_minutes",
        "caregiver",
        "notes"
    }

    if not set(fields).issubset(allowed):
        raise ValueError("Niedozwolona zmiana historii.")

    with closing(get_connection()) as conn:
        with conn:

            conn.execute("BEGIN IMMEDIATE")

            require_document_access(conn, master_key)

            profile = require_profile(
                conn, profile_id, master_key
            )

            if not profile["active"]:
                raise ValueError("Profil jest archiwalny.")

            row = conn.execute("""
                SELECT *
                FROM care_history
                WHERE id = ? AND profile_id = ?
            """, (history_id, profile_id)).fetchone()

            if row is None:
                return False

            data = decode_history(row, master_key)

            task_id = data.pop("task_id")
            task_name = data.pop("task_name")
            task_category = data.pop("task_category")

            data.pop("id")
            data.pop("profile_id")

            schedule_id = data.pop("schedule_id", None)

            data.update(fields)
            data = validate_history(**data)

            if schedule_id is not None:
                data["schedule_id"] = schedule_id

            data["task_name"] = task_name
            data["task_category"] = task_category

            encrypted = encode_history(
                history_id, profile_id, task_id,
                data, master_key
            )

            cursor = conn.execute("""
                UPDATE care_history
                SET encrypted_data = ?
                WHERE id = ? AND profile_id = ?
            """, (
                encrypted,
                history_id,
                profile_id
            ))

            return cursor.rowcount == 1



def record_schedule_occurrence(
    profile_id,
    schedule_id,
    master_key,
    day,
    status,
    duration_minutes=0,
    caregiver="",
    notes=""
):

    validate_id(schedule_id)

    if type(day) is not date:
        raise ValueError("Nieprawidlowa data.")

    history_id = uuid4().hex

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
                raise ValueError("Harmonogram nie istnieje.")

            schedule = decode_schedule(row, master_key)

            task_id = schedule.pop("task_id")
            schedule.pop("id")
            schedule.pop("profile_id")

            task = require_task(
                conn, profile_id, task_id, master_key
            )

            if not profile["active"] or not task["active"]:
                raise ValueError(
                    "Profil lub czynnosc archiwalna."
                )

            if not occurs_on(schedule, day):
                raise ValueError(
                    "Brak czynnosci w wybranym dniu."
                )

            scheduled = datetime.combine(
                day,
                time.fromisoformat(
                    schedule["scheduled_time"]
                )
            )

            if scheduled > datetime.now():
                raise ValueError(
                    "Termin czynnosci jeszcze nie nastapil."
                )

            scheduled_at = scheduled.isoformat(
                timespec="seconds"
            )

            rows = conn.execute("""
                SELECT *
                FROM care_history
                WHERE profile_id = ?
                  AND task_id = ?
            """, (profile_id, task_id)).fetchall()

            for previous in rows:

                entry = decode_history(
                    previous, master_key
                )

                if (
                    entry.get("schedule_id") == schedule_id
                    and entry["scheduled_at"][:10] == day.isoformat()
                ):
                    raise ValueError(
                        "Termin zostal juz zapisany."
                    )

            data = validate_history(
                status=status,
                scheduled_at=scheduled_at,
                duration_minutes=duration_minutes,
                caregiver=caregiver,
                notes=notes
            )

            data["schedule_id"] = schedule_id
            data["task_name"] = task["name"]
            data["task_category"] = task["category"]

            encrypted = encode_history(
                history_id,
                profile_id,
                task_id,
                data,
                master_key
            )

            conn.execute("""
                INSERT INTO care_history (
                    id,
                    profile_id,
                    task_id,
                    encrypted_data
                )
                VALUES (?, ?, ?, ?)
            """, (
                history_id,
                profile_id,
                task_id,
                encrypted
            ))

    return history_id

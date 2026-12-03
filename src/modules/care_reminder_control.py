from modules.care_crypto import (
    encrypt_care_record,
    decrypt_care_record
)


def disable_care_reminders(
    conn, profile_id, master_key, task_id=None
):

    query = """
        SELECT id, profile_id, task_id, encrypted_data
        FROM care_schedule
        WHERE profile_id = ?
    """

    params = [profile_id]

    if task_id is not None:
        query += " AND task_id = ?"
        params.append(task_id)

    rows = conn.execute(query, params).fetchall()

    for row in rows:

        data = decrypt_care_record(
            "schedule",
            row["id"],
            row["profile_id"],
            row["encrypted_data"],
            master_key
        )

        if data.get("task_id") != row["task_id"]:
            raise ValueError("Niezgodne powiazanie czynnosci.")

        data["reminder_enabled"] = False

        encrypted = encrypt_care_record(
            "schedule",
            row["id"],
            row["profile_id"],
            data,
            master_key
        )

        conn.execute("""
            UPDATE care_schedule
            SET encrypted_data = ?,
                reminder_enabled = 0,
                next_reminder_at = NULL
            WHERE id = ? AND profile_id = ?
        """, (
            encrypted,
            row["id"],
            profile_id
        ))

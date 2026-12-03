from contextlib import closing
from modules.database import get_connection, init_database


def migrate():
    init_database()

    with closing(get_connection()) as conn:
        with conn:
            conn.execute("BEGIN IMMEDIATE")

            columns = {
                row["name"]
                for row in conn.execute(
                    "PRAGMA table_info(medications)"
                )
            }

            new_columns = {
                "strength": "TEXT NOT NULL DEFAULT ''",
                "strength_unit": "TEXT NOT NULL DEFAULT ''",
                "dose_amount": "TEXT NOT NULL DEFAULT ''",
                "dose_unit": "TEXT NOT NULL DEFAULT ''",
                "reminder": "INTEGER NOT NULL DEFAULT 0"
            }

            for name, definition in new_columns.items():
                if name not in columns:
                    conn.execute(
                        f"ALTER TABLE medications "
                        f"ADD COLUMN {name} {definition}"
                    )

            conn.execute("""
                CREATE TABLE IF NOT EXISTS medication_schedule (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    medication_id INTEGER NOT NULL,
                    weekday INTEGER NOT NULL
                        CHECK(weekday BETWEEN 0 AND 6),
                    time TEXT NOT NULL,
                    FOREIGN KEY(medication_id)
                        REFERENCES medications(id)
                        ON DELETE CASCADE,
                    UNIQUE(medication_id, weekday, time)
                )
            """)

            version = conn.execute(
                "PRAGMA user_version"
            ).fetchone()[0]

            if version < 2:
                conn.execute("PRAGMA user_version = 2")


        if [row[0] for row in conn.execute("PRAGMA integrity_check")] != ["ok"]:
            raise RuntimeError("Blad integralnosci bazy danych.")



if __name__ == "__main__":
    migrate()

from contextlib import closing
from modules.database import get_connection
from modules.migration import migrate


def init_history():
    migrate()

    with closing(get_connection()) as conn:
        with conn:
            conn.execute("BEGIN IMMEDIATE")

            conn.execute("""
                CREATE TABLE IF NOT EXISTS medication_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    medication_id INTEGER NOT NULL,
                    medication_name TEXT NOT NULL,
                    strength TEXT NOT NULL DEFAULT '',
                    dosage TEXT NOT NULL,
                    scheduled_date TEXT NOT NULL,
                    scheduled_time TEXT NOT NULL,
                    confirmed_at TEXT NOT NULL,
                    cancelled_at TEXT,
                    UNIQUE(
                        medication_id,
                        scheduled_date,
                        scheduled_time
                    )
                )
            """)

            conn.execute("""
                CREATE INDEX IF NOT EXISTS
                idx_history_date
                ON medication_history(scheduled_date)
            """)

            version = conn.execute(
                "PRAGMA user_version"
            ).fetchone()[0]

            if version < 3:
                conn.execute("PRAGMA user_version = 3")


        if [row[0] for row in conn.execute("PRAGMA integrity_check")] != ["ok"]:
            raise RuntimeError("Blad integralnosci bazy danych.")


if __name__ == "__main__":
    init_history()

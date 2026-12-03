from contextlib import closing

from modules.database import get_connection
from modules.document_repository import (
    init_documents,
    require_document_access
)


CARE_SCHEMA_VERSION = 9


def init_care():

    with closing(get_connection()) as conn:
        version = conn.execute(
            "PRAGMA user_version"
        ).fetchone()[0]

        if version > CARE_SCHEMA_VERSION:
            raise RuntimeError(
                "Nieobslugiwana wersja bazy danych."
            )

    init_documents()

    with closing(get_connection()) as conn:
        with conn:

            conn.execute("BEGIN IMMEDIATE")

            version = conn.execute(
                "PRAGMA user_version"
            ).fetchone()[0]

            if version not in (8, 9):
                raise RuntimeError(
                    "Nieprawidlowa wersja bazy danych."
                )

            conn.execute("""
                CREATE TABLE IF NOT EXISTS care_profiles (
                    id TEXT PRIMARY KEY NOT NULL,
                    vault_id INTEGER NOT NULL DEFAULT 1
                        CHECK(vault_id = 1),
                    encrypted_data BLOB NOT NULL
                        CHECK(length(encrypted_data) >= 34),
                    FOREIGN KEY(vault_id)
                        REFERENCES document_vault(id)
                        ON DELETE RESTRICT
                )
            """)

            conn.execute("""
                CREATE TABLE IF NOT EXISTS care_tasks (
                    id TEXT PRIMARY KEY NOT NULL,
                    profile_id TEXT NOT NULL,
                    encrypted_data BLOB NOT NULL
                        CHECK(length(encrypted_data) >= 34),
                    FOREIGN KEY(profile_id)
                        REFERENCES care_profiles(id)
                        ON DELETE RESTRICT,
                    UNIQUE(id, profile_id)
                )
            """)

            conn.execute("""
                CREATE TABLE IF NOT EXISTS care_schedule (
                    id TEXT PRIMARY KEY NOT NULL,
                    profile_id TEXT NOT NULL,
                    task_id TEXT NOT NULL,
                    encrypted_data BLOB NOT NULL
                        CHECK(length(encrypted_data) >= 34),
                    next_reminder_at TEXT,
                    reminder_enabled INTEGER NOT NULL DEFAULT 0
                        CHECK(reminder_enabled IN (0, 1)),
                    FOREIGN KEY(task_id, profile_id)
                        REFERENCES care_tasks(id, profile_id)
                        ON DELETE RESTRICT
                )
            """)

            conn.execute("""
                CREATE TABLE IF NOT EXISTS care_history (
                    id TEXT PRIMARY KEY NOT NULL,
                    profile_id TEXT NOT NULL,
                    task_id TEXT NOT NULL,
                    encrypted_data BLOB NOT NULL
                        CHECK(length(encrypted_data) >= 34),
                    FOREIGN KEY(task_id, profile_id)
                        REFERENCES care_tasks(id, profile_id)
                        ON DELETE RESTRICT
                )
            """)

            conn.execute("""
                CREATE TABLE IF NOT EXISTS care_contacts (
                    id TEXT PRIMARY KEY NOT NULL,
                    profile_id TEXT NOT NULL,
                    encrypted_data BLOB NOT NULL
                        CHECK(length(encrypted_data) >= 34),
                    FOREIGN KEY(profile_id)
                        REFERENCES care_profiles(id)
                        ON DELETE RESTRICT
                )
            """)

            conn.execute("""
                CREATE TABLE IF NOT EXISTS care_notes (
                    id TEXT PRIMARY KEY NOT NULL,
                    profile_id TEXT NOT NULL,
                    encrypted_data BLOB NOT NULL
                        CHECK(length(encrypted_data) >= 34),
                    FOREIGN KEY(profile_id)
                        REFERENCES care_profiles(id)
                        ON DELETE RESTRICT
                )
            """)

            indexes = (
                ("care_tasks", "profile_id"),
                ("care_schedule", "profile_id"),
                ("care_schedule", "task_id"),
                ("care_schedule", "next_reminder_at"),
                ("care_history", "profile_id"),
                ("care_history", "task_id"),
                ("care_contacts", "profile_id"),
                ("care_notes", "profile_id"),
            )

            for table, column in indexes:
                conn.execute(
                    f"CREATE INDEX IF NOT EXISTS "
                    f"idx_{table}_{column} "
                    f"ON {table}({column})"
                )

            if conn.execute(
                "PRAGMA foreign_key_check"
            ).fetchall():
                raise RuntimeError(
                    "Blad integralnosci relacji."
                )

            conn.execute("PRAGMA user_version = 9")


if __name__ == "__main__":
    init_care()

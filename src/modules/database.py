import sqlite3
import os
from pathlib import Path
from contextlib import closing

from modules.storage_security import (
    secure_directory,
    secure_database_file
)


BASE_DIR = Path(__file__).resolve().parent.parent
if os.name == "nt":
    USER_DIR = Path(os.environ["LOCALAPPDATA"]) / "HumanAssistant"
else:
    USER_DIR = BASE_DIR

DATA_DIR = USER_DIR / "data"
BACKUP_DIR = USER_DIR / "backups"
DB_PATH = DATA_DIR / "human_assistant.db"


def get_connection():
    if os.name == "nt":
        secure_directory(USER_DIR)

    secure_directory(DATA_DIR)
    secure_directory(BACKUP_DIR)

    secure_database_file(DB_PATH)

    for suffix in ("-journal", "-wal", "-shm"):
        sidecar = Path(str(DB_PATH) + suffix)

        if os.path.lexists(sidecar):
            secure_database_file(sidecar)
    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def init_database():
    with closing(get_connection()) as conn:
        with conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS medications (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    dosage TEXT NOT NULL,
                    time TEXT NOT NULL,
                    notes TEXT DEFAULT '',
                    active INTEGER NOT NULL DEFAULT 1
                        CHECK(active IN (0, 1)),
                    created_at TEXT NOT NULL
                        DEFAULT CURRENT_TIMESTAMP
                )
            """)


if __name__ == "__main__":
    init_database()

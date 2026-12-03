import os
import stat
import sqlite3

from contextlib import closing

from modules.database import BACKUP_DIR, DATA_DIR, DB_PATH

from modules.document_crypto import (
    KEY_SIZE,
    NONCE_SIZE,
    SALT_SIZE,
    ARGON2_MEMORY,
    ARGON2_TIME,
    ARGON2_PARALLELISM
)

from modules.document_security_config import AUTO_LOCK_SECONDS


def check_permissions(path, expected, directory=False):

    try:
        if os.name == "nt":
            from modules.windows_storage_security import (
                verify_windows_path
            )

            try:
                verify_windows_path(path, directory=directory)
                return True, "Uprawnienia NTFS poprawne."

            except Exception:
                return False, "Niepoprawne lub niedostepne uprawnienia NTFS."

        info = path.lstat()

        correct_type = (
            stat.S_ISDIR(info.st_mode)
            if directory else
            stat.S_ISREG(info.st_mode)
        )

        mode = stat.S_IMODE(info.st_mode)

        valid = (
            correct_type
            and info.st_uid == os.getuid()
            and mode == expected
        )

        return (
            valid,
            f"{mode:04o}, oczekiwano {expected:04o}"
        )

    except OSError:
        return False, "Brak dostepu lub pliku."


def run_security_checks():

    results = []

    def add(name, valid, details):
        results.append({
            "name": name,
            "ok": bool(valid),
            "details": details
        })

    for name, path, mode, directory in (
        ("Katalog danych", DATA_DIR, 0o700, True),
        ("Baza danych", DB_PATH, 0o600, False),
        ("Katalog kopii", BACKUP_DIR, 0o700, True)
    ):
        valid, details = check_permissions(
            path, mode, directory
        )
        add(name, valid, details)

    try:
        if DATA_DIR.is_symlink() or DB_PATH.is_symlink():
            raise ValueError("Wykryto dowiazanie symboliczne.")

        uri = DB_PATH.resolve().as_uri() + "?mode=ro"

        with closing(sqlite3.connect(uri, uri=True)) as conn:

            conn.execute("PRAGMA trusted_schema = OFF")
            conn.execute("PRAGMA query_only = ON")
            conn.execute("BEGIN")

            integrity = conn.execute(
                "PRAGMA integrity_check"
            ).fetchall()

            valid = integrity == [("ok",)]

            add(
                "Integralnosc bazy",
                valid,
                "OK" if valid else "Wykryto bledy."
            )

            errors = conn.execute(
                "PRAGMA foreign_key_check"
            ).fetchall()

            add(
                "Powiazania rekordow",
                not errors,
                f"Liczba bledow: {len(errors)}"
            )

            version = conn.execute(
                "PRAGMA user_version"
            ).fetchone()[0]

            add(
                "Wersja bazy",
                version == 9,
                str(version)
            )

    except Exception:
        add(
            "Kontrola bazy",
            False,
            "Nie udalo sie sprawdzic bazy."
        )

    add(
        "Parametry AES-256-GCM",
        KEY_SIZE == 32 and NONCE_SIZE == 12,
        f"Klucz: {KEY_SIZE * 8} bit"
    )

    add(
        "Parametry Argon2id",
        SALT_SIZE >= 16
        and ARGON2_MEMORY >= 65536
        and ARGON2_TIME >= 3
        and ARGON2_PARALLELISM >= 1,
        f"Pamiec: {ARGON2_MEMORY // 1024} MB"
    )

    add(
        "Automatyczna blokada sejfu",
        0 < AUTO_LOCK_SECONDS <= 300,
        f"{AUTO_LOCK_SECONDS} sekund"
    )

    return results

import os

from PySide6.QtWidgets import QDialog, QMessageBox

from modules.database import DB_PATH, BACKUP_DIR
from modules.backup_key_store import (
    KEY_FILENAME,
    load_backup_key,
    _initialize_backup_key
)
from modules.backup_restore_dialog import BackupRestoreDialog
from modules.backup_replace import replace_database
from modules.backup_lock import backup_lock


def run_restore(application_lock):

    if not application_lock.is_locked():
        return False

    snapshot = None
    key = None
    recovered_key = None
    dialog = None

    try:

        if os.name != "nt":
            raise RuntimeError("Wymagany system Windows.")

        if os.path.lexists(BACKUP_DIR / KEY_FILENAME):

            try:
                key = load_backup_key(BACKUP_DIR)

            except Exception:

                QMessageBox.warning(
                    None,
                    "Magazyn kopii zapasowych",
                    "Nie można odczytać magazynu klucza kopii. "
                    "Istniejący magazyn został zachowany. "
                    "Przywracanie danych zostało wstrzymane. "
                    "Skontaktuj się z pomocą techniczną."
                )

                return False

        dialog = BackupRestoreDialog(BACKUP_DIR)

        if dialog.exec() != QDialog.DialogCode.Accepted:
            return False

        snapshot, recovered_key = dialog.take_snapshot()

        if snapshot is None or recovered_key is None:
            return False

        with backup_lock(BACKUP_DIR):

            if key is None:

                key = _initialize_backup_key(
                    BACKUP_DIR,
                    recovered_key,
                    recovered=True
                )

            replace_database(
                snapshot,
                DB_PATH,
                BACKUP_DIR,
                key,
                application_lock
            )

    except Exception:

        QMessageBox.warning(
            None,
            "Przywracanie danych",
            "Nie udało się przywrócić danych. "
            "Sprawdź dostępność kopii i konfigurację programu."
        )

        return False

    finally:

        snapshot = None
        key = None
        recovered_key = None

        if dialog is not None:
            dialog.clear_sensitive()
            dialog.deleteLater()

    QMessageBox.information(
        None,
        "Przywracanie danych",
        "Dane zostały przywrócone. "
        "Jeśli istniała poprzednia baza, została zabezpieczona. "
        "Do sejfu użyj hasła z przywróconej kopii."
    )

    return True

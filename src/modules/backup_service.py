from pathlib import Path

from modules.backup_lock import backup_lock
from modules.backup_snapshot import create_snapshot
from modules.backup_validation import validate_snapshot
from modules.backup_storage import save_backup
from modules.backup_rotation import (
    backup_due,
    rotate_backups
)
from modules.backup_key_store import load_backup_key
from modules.backup_key_protection import validate_backup_key


def run_backup(directory, force=False):

    directory = Path(directory)

    with backup_lock(directory):

        key = validate_backup_key(
            load_backup_key(directory)
        )

        if not force and not backup_due(directory, key):
            return None

        snapshot = create_snapshot()

        validate_snapshot(snapshot)

        destination = save_backup(
            snapshot,
            key,
            directory
        )

        removed = rotate_backups(
            directory,
            key,
            destination
        )

        return {
            "path": destination,
            "removed": removed
        }

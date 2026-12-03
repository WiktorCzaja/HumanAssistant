import re

from datetime import datetime, timezone, timedelta
from pathlib import Path

from modules.backup_crypto import decrypt_backup
from modules.backup_validation import validate_snapshot


BACKUP_INTERVAL = timedelta(hours=24)
BACKUP_LIMIT = 7

NAME_PATTERN = re.compile(
    r"HumanAssistant_(\d{8}_\d{6})_[0-9a-f]{32}\.hab"
)


def valid_backups(directory, key):

    results = []

    for path in Path(directory).glob("*.hab"):

        if path.is_symlink() or not path.is_file():
            continue

        match = NAME_PATTERN.fullmatch(path.name)

        if not match:
            continue

        try:
            stamp = datetime.strptime(
                match.group(1), "%Y%m%d_%H%M%S"
            ).replace(tzinfo=timezone.utc)

            snapshot = decrypt_backup(path.read_bytes(), key)
            validate_snapshot(snapshot)

        except Exception:
            continue

        results.append((stamp, path))

    return sorted(results, reverse=True)


def backup_due(directory, key, now=None):

    now = now or datetime.now(timezone.utc)

    copies = valid_backups(directory, key)

    if not copies:
        return True

    latest = copies[0][0]

    if latest > now:
        return True

    return now - latest >= BACKUP_INTERVAL


def rotate_backups(directory, key, new_backup):

    copies = valid_backups(directory, key)

    new_backup = Path(new_backup)

    if new_backup not in [path for _, path in copies]:
        raise ValueError("Nowa kopia nie przeszla weryfikacji.")

    keep = {new_backup}

    for _, path in copies:

        if len(keep) >= BACKUP_LIMIT:
            break

        keep.add(path)

    removed = 0

    for _, path in copies:

        if path not in keep:
            path.unlink()
            removed += 1

    return removed

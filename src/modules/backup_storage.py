import os
import tempfile

from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from modules.backup_crypto import (
    encrypt_backup,
    decrypt_backup
)

from modules.storage_security import secure_directory
from modules.safe_file import protect_file, publish_file


def save_backup(snapshot, key, directory):

    directory = secure_directory(Path(directory))

    content = encrypt_backup(snapshot, key)

    stamp = datetime.now(timezone.utc).strftime(
        "%Y%m%d_%H%M%S"
    )

    destination = directory / (
        f"HumanAssistant_{stamp}_{uuid4().hex}.hab"
    )

    temporary = None

    try:

        with tempfile.NamedTemporaryFile(
            mode="wb",
            dir=directory,
            prefix=".backup_",
            suffix=".tmp",
            delete=False
        ) as stream:

            temporary = Path(stream.name)

            protect_file(stream)
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())

        if decrypt_backup(
            temporary.read_bytes(), key
        ) != snapshot:
            raise ValueError("Nieprawidlowa kopia.")

        publish_file(temporary, destination)

        return destination

    finally:

        if temporary is not None:
            temporary.unlink(missing_ok=True)

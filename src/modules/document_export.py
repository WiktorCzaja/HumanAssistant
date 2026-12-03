import os
import tempfile

from pathlib import Path
from modules.safe_file import protect_file, publish_file

from modules.document_preview_data import load_preview_data


def export_document(session, document_id, destination):

    session.get_master_key()

    data = load_preview_data(session, document_id)

    destination = Path(destination)

    if destination.suffix.lower() != data["extension"]:
        raise ValueError("Niezgodne rozszerzenie pliku.")

    if destination.is_symlink():
        raise ValueError("Niedozwolone dowiazanie symboliczne.")

    if destination.exists():
        raise FileExistsError("Plik docelowy juz istnieje.")

    session.get_master_key()

    temporary = None

    try:

        fd, temporary = tempfile.mkstemp(
            prefix=".human_assistant_",
            suffix=".tmp",
            dir=destination.parent
        )

        with os.fdopen(fd, "wb") as stream:

            protect_file(stream)

            stream.write(data["content"])
            stream.flush()

            os.fsync(stream.fileno())

        session.get_master_key()

        publish_file(temporary, destination)

        return destination

    finally:

        if temporary is not None:

            Path(temporary).unlink(missing_ok=True)

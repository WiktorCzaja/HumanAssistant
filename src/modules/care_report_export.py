import os
import tempfile

from pathlib import Path
from modules.safe_file import protect_file, publish_file


def export_care_report(session, content, destination):

    session.get_master_key()

    if not isinstance(content, bytes):
        raise ValueError("Nieprawidlowe dane PDF.")

    if not content.startswith(b"%PDF-"):
        raise ValueError("Nieprawidlowy dokument PDF.")

    destination = Path(destination)

    if destination.suffix.lower() != ".pdf":
        raise ValueError("Wymagane rozszerzenie PDF.")

    if destination.exists() or destination.is_symlink():
        raise FileExistsError("Plik juz istnieje.")

    temporary = None

    try:

        fd, name = tempfile.mkstemp(
            prefix=".care_report_",
            suffix=".tmp",
            dir=destination.parent
        )

        temporary = Path(name)

        with os.fdopen(fd, "wb") as stream:

            protect_file(stream)

            stream.write(content)
            stream.flush()

            os.fsync(stream.fileno())

        session.get_master_key()

        publish_file(temporary, destination)

        return destination

    finally:

        if temporary is not None:
            temporary.unlink(missing_ok=True)

import warnings

from io import BytesIO
from PIL import Image, UnidentifiedImageError

import os
import stat

from pathlib import Path

from modules.document_security_config import (
    MAX_DOCUMENT_SIZE,
    ALLOWED_EXTENSIONS
)


def validate_signature(content, extension):

    signatures = {
        ".pdf": b"%PDF-",
        ".jpg": b"\xff\xd8\xff",
        ".jpeg": b"\xff\xd8\xff",
        ".png": b"\x89PNG\r\n\x1a\n",
        ".docx": b"PK\x03\x04"
    }

    if extension not in signatures:
        raise ValueError("Nieobsługiwany format pliku.")

    if not content.startswith(signatures[extension]):
        raise ValueError(
            "Zawartość pliku nie odpowiada rozszerzeniu."
        )


def read_document_file(filename):

    path = Path(filename)

    extension = path.suffix.lower()

    if extension not in ALLOWED_EXTENSIONS:
        raise ValueError("Nieobsługiwany format pliku.")

    if os.name == "nt":
        import msvcrt
        import win32file
        import win32con

        handle = win32file.CreateFile(
            str(path), win32con.GENERIC_READ,
            win32con.FILE_SHARE_READ, None,
            win32con.OPEN_EXISTING,
            0x00200000, None  # FILE_FLAG_OPEN_REPARSE_POINT
        )
        try:
            if win32file.GetFileType(handle) != 1:
                raise ValueError("Wybrany obiekt nie jest plikiem dyskowym.")
            attributes = win32file.GetFileInformationByHandle(handle)[0]
            if attributes & 0x410:  # REPARSE_POINT or DIRECTORY
                raise ValueError("Niedozwolony typ pliku.")
            raw = handle.Detach()
            try:
                fd = msvcrt.open_osfhandle(raw, os.O_RDONLY | os.O_BINARY)
            except BaseException:
                win32file.CloseHandle(raw)
                raise
        finally:
            handle.Close()
    else:
        flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
        fd = os.open(path, flags)

    with os.fdopen(fd, "rb") as file:

        info = os.fstat(file.fileno())

        if not stat.S_ISREG(info.st_mode):
            raise ValueError(
                "Wybrany obiekt nie jest zwykłym plikiem."
            )

        if info.st_size == 0:
            raise ValueError("Dokument jest pusty.")

        if info.st_size > MAX_DOCUMENT_SIZE:
            raise ValueError(
                "Dokument przekracza limit 50 MiB."
            )

        content = file.read(MAX_DOCUMENT_SIZE + 1)

    if not content:
        raise ValueError("Dokument jest pusty.")

    if len(content) > MAX_DOCUMENT_SIZE:
        raise ValueError(
            "Dokument przekracza limit 50 MiB."
        )

    validate_signature(content, extension)

    return {
        "original_filename": path.name,
        "extension": extension,
        "size": len(content),
        "content": content
    }


MAX_IMAGE_PIXELS = 25000000
MAX_IMAGE_DIMENSION = 12000


def validate_image(content, extension):

    formats = {
        ".jpg": "JPEG",
        ".jpeg": "JPEG",
        ".png": "PNG"
    }

    if extension not in formats:
        raise ValueError("Nieobsługiwany format obrazu.")

    validate_signature(content, extension)

    try:

        with warnings.catch_warnings():

            warnings.simplefilter(
                "error",
                Image.DecompressionBombWarning
            )

            with Image.open(
                BytesIO(content),
                formats=[formats[extension]]
            ) as image:

                if image.format != formats[extension]:
                    raise ValueError(
                        "Nieprawidłowy format obrazu."
                    )

                width, height = image.size

                if width <= 0 or height <= 0:
                    raise ValueError(
                        "Nieprawidłowe wymiary obrazu."
                    )

                if (
                    width > MAX_IMAGE_DIMENSION
                    or height > MAX_IMAGE_DIMENSION
                    or width * height > MAX_IMAGE_PIXELS
                ):
                    raise ValueError(
                        "Obraz przekracza dozwolone wymiary."
                    )

                if getattr(image, "n_frames", 1) != 1:
                    raise ValueError(
                        "Obrazy wieloklatkowe nie są obsługiwane."
                    )

                image.verify()

            with Image.open(
                BytesIO(content),
                formats=[formats[extension]]
            ) as image:

                image.load()

    except (
        UnidentifiedImageError,
        Image.DecompressionBombError,
        Image.DecompressionBombWarning,
        OSError,
        SyntaxError
    ) as error:

        raise ValueError(
            "Obraz jest uszkodzony lub niebezpieczny."
        ) from error

    return {
        "width": width,
        "height": height,
        "format": formats[extension]
    }


MAX_PDF_PAGES = 1000
MAX_PDF_PAGE_POINTS = 14400


def validate_pdf(content):

    from PySide6.QtCore import QByteArray, QBuffer, QIODevice
    from PySide6.QtWidgets import QApplication
    from PySide6.QtPdf import QPdfDocument

    validate_signature(content, ".pdf")

    if len(content) > MAX_DOCUMENT_SIZE:
        raise ValueError("Dokument przekracza limit 50 MiB.")

    if QApplication.instance() is None:
        raise RuntimeError(
            "Kontrola PDF wymaga uruchomionej aplikacji Qt."
        )

    if not content.rstrip().endswith(b"%%EOF"):
        raise ValueError(
            "Brak prawidłowego zakończenia dokumentu PDF."
        )

    buffer = QBuffer()
    buffer.setData(QByteArray(content))

    if not buffer.open(QIODevice.OpenModeFlag.ReadOnly):
        raise ValueError("Nie można odczytać dokumentu PDF.")

    document = QPdfDocument()

    try:

        document.load(buffer)

        if document.status() != QPdfDocument.Status.Ready:
            raise ValueError(
                "Dokument PDF jest uszkodzony, "
                "zaszyfrowany lub nieobsługiwany."
            )

        pages = document.pageCount()

        if pages < 1:
            raise ValueError("Dokument PDF nie zawiera stron.")

        if pages > MAX_PDF_PAGES:
            raise ValueError(
                "Dokument PDF przekracza limit 1000 stron."
            )

        for page in range(pages):

            size = document.pagePointSize(page)

            width = size.width()
            height = size.height()

            if not (
                0 < width <= MAX_PDF_PAGE_POINTS
                and 0 < height <= MAX_PDF_PAGE_POINTS
            ):
                raise ValueError(
                    "Niedozwolone wymiary strony PDF."
                )

        return {
            "format": "PDF",
            "pages": pages
        }

    finally:

        document.close()
        buffer.close()


MAX_DOCX_ENTRIES = 2000
MAX_DOCX_UNCOMPRESSED = 100 * 1024 * 1024
MAX_DOCX_ENTRY_SIZE = 25 * 1024 * 1024
MAX_DOCX_RATIO = 200


def validate_docx(content):

    import zipfile

    from pathlib import PurePosixPath
    from docx import Document

    validate_signature(content, ".docx")

    if len(content) > MAX_DOCUMENT_SIZE:
        raise ValueError("Dokument przekracza limit 50 MiB.")

    try:

        with zipfile.ZipFile(BytesIO(content)) as archive:

            entries = archive.infolist()

            if len(entries) > MAX_DOCX_ENTRIES:
                raise ValueError(
                    "Dokument zawiera zbyt wiele elementów."
                )

            names = [entry.filename for entry in entries]

            if len(names) != len(set(names)):
                raise ValueError(
                    "Dokument zawiera powielone elementy."
                )

            required = {
                "[Content_Types].xml",
                "_rels/.rels",
                "word/document.xml"
            }

            if not required.issubset(set(names)):
                raise ValueError(
                    "Nieprawidłowa struktura dokumentu DOCX."
                )

            total_size = 0

            for entry in entries:

                name = entry.filename
                internal_path = PurePosixPath(name)

                if (
                    internal_path.is_absolute()
                    or ".." in internal_path.parts
                    or chr(92) in name
                    or ":" in name
                ):
                    raise ValueError(
                        "Niedozwolona ścieżka w dokumencie."
                    )

                if entry.flag_bits & 1:
                    raise ValueError(
                        "Zaszyfrowane archiwa nie są obsługiwane."
                    )

                if entry.compress_type not in (
                    zipfile.ZIP_STORED,
                    zipfile.ZIP_DEFLATED
                ):
                    raise ValueError(
                        "Nieobsługiwana metoda kompresji."
                    )

                if entry.file_size > MAX_DOCX_ENTRY_SIZE:
                    raise ValueError(
                        "Element dokumentu jest zbyt duży."
                    )

                total_size += entry.file_size

                if total_size > MAX_DOCX_UNCOMPRESSED:
                    raise ValueError(
                        "Dokument przekracza limit dekompresji."
                    )

                ratio = entry.file_size / max(
                    1, entry.compress_size
                )

                if ratio > MAX_DOCX_RATIO:
                    raise ValueError(
                        "Nadmierny współczynnik kompresji."
                    )

                lower_name = name.lower()

                if (
                    "vbaproject" in lower_name
                    or lower_name.startswith("word/activex/")
                    or lower_name.startswith("word/embeddings/")
                ):
                    raise ValueError(
                        "Dokument zawiera niedozwolone elementy."
                    )

            if archive.testzip() is not None:
                raise ValueError(
                    "Uszkodzona zawartość dokumentu."
                )

        document = Document(BytesIO(content))

        return {
            "format": "DOCX",
            "paragraphs": len(document.paragraphs),
            "tables": len(document.tables),
            "entries": len(entries),
            "uncompressed_size": total_size
        }

    except ValueError:
        raise

    except Exception as error:

        raise ValueError(
            "Dokument DOCX jest uszkodzony lub nieobsługiwany."
        ) from error


def validate_document(content, extension):

    if not isinstance(content, bytes):
        raise ValueError("Nieprawidłowa zawartość dokumentu.")

    if not content:
        raise ValueError("Dokument jest pusty.")

    if len(content) > MAX_DOCUMENT_SIZE:
        raise ValueError("Dokument przekracza limit 50 MiB.")

    extension = extension.lower()

    if extension not in ALLOWED_EXTENSIONS:
        raise ValueError("Nieobsługiwany format dokumentu.")

    validate_signature(content, extension)

    if extension == ".pdf":
        return validate_pdf(content)

    if extension == ".docx":
        return validate_docx(content)

    if extension in (".jpg", ".jpeg", ".png"):
        return validate_image(content, extension)

    raise ValueError("Nieobsługiwany format dokumentu.")


def import_document(
    filename,
    master_key,
    title,
    category,
    document_date,
    description="",
    access_check=None
):

    from modules.document_repository import (
        add_document,
        get_vault_settings
    )

    from modules.document_vault import (
        require_valid_master_key
    )

    from modules.document_metadata import validate_metadata

    settings = get_vault_settings()

    if settings is None:
        raise ValueError("Sejf nie został utworzony.")

    require_valid_master_key(master_key, settings)

    metadata = validate_metadata(
        title=title,
        category=category,
        document_date=document_date,
        original_filename=Path(filename).name,
        description=description
    )

    file_data = read_document_file(filename)

    validate_document(
        file_data["content"],
        file_data["extension"]
    )

    if access_check is not None:
        access_check()

    document_id = add_document(
        master_key=master_key,
        content=file_data["content"],
        title=metadata["title"],
        category=metadata["category"],
        document_date=metadata["document_date"],
        original_filename=file_data["original_filename"],
        description=metadata["description"]
    )

    return document_id

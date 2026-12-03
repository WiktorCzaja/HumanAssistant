from modules.document_repository import (
    get_document_metadata,
    get_document_content
)

from modules.document_import import validate_document

from modules.document_security_config import (
    ALLOWED_EXTENSIONS,
    MAX_DOCUMENT_SIZE
)


def load_preview_data(session, document_id):

    master_key = session.get_master_key()

    metadata = get_document_metadata(
        document_id, master_key
    )

    if metadata is None:
        raise ValueError("Dokument nie istnieje.")

    extension = metadata["extension"]

    if extension not in ALLOWED_EXTENSIONS:
        raise ValueError("Nieobslugiwany format dokumentu.")

    session.check_timeout()

    master_key = session.get_master_key()

    content = get_document_content(
        document_id, master_key
    )

    if not isinstance(content, bytes) or not content:
        raise ValueError("Brak zawartosci dokumentu.")

    if len(content) > MAX_DOCUMENT_SIZE:
        raise ValueError("Dokument jest zbyt duzy.")

    if len(content) != metadata["size"]:
        raise ValueError("Niezgodny rozmiar dokumentu.")

    session.get_master_key()

    details = validate_document(
        content, extension
    )

    session.get_master_key()

    return {
        "metadata": metadata,
        "content": content,
        "extension": extension,
        "details": details
    }

from modules.document_crypto import (
    encrypt_data,
    decrypt_data
)


BACKUP_HEADER = b"HABACKUP\x01"
BACKUP_CONTEXT = b"human-assistant-backup-v1"


def encrypt_backup(snapshot, key):

    if not isinstance(snapshot, bytes):
        raise TypeError("Nieprawidlowy format kopii.")

    if not snapshot.startswith(b"SQLite format 3\x00"):
        raise ValueError("Nieprawidlowy format SQLite.")

    return BACKUP_HEADER + encrypt_data(
        snapshot,
        key,
        BACKUP_CONTEXT
    )


def decrypt_backup(content, key):

    if not isinstance(content, bytes):
        raise TypeError("Nieprawidlowy format kopii.")

    if not content.startswith(BACKUP_HEADER):
        raise ValueError("Nieprawidlowy naglowek kopii.")

    snapshot = decrypt_data(
        content[len(BACKUP_HEADER):],
        key,
        BACKUP_CONTEXT
    )

    if not snapshot.startswith(b"SQLite format 3\x00"):
        raise ValueError("Nieprawidlowy format SQLite.")

    return snapshot

import os
import sys


def generate_backup_key():
    return os.urandom(32)


def validate_backup_key(key):

    if not isinstance(key, bytes) or len(key) != 32:
        raise ValueError("Nieprawidlowy klucz kopii.")

    return key


def protect_backup_key(key):

    validate_backup_key(key)

    if sys.platform != "win32":
        raise RuntimeError("DPAPI wymaga systemu Windows.")

    import win32crypt

    return win32crypt.CryptProtectData(
        key,
        "Human Assistant Backup",
        None,
        None,
        None,
        0x01
    )


def unprotect_backup_key(content):

    if sys.platform != "win32":
        raise RuntimeError("DPAPI wymaga systemu Windows.")

    import win32crypt

    description, key = win32crypt.CryptUnprotectData(
        content,
        None,
        None,
        None,
        0x01
    )

    return validate_backup_key(key)

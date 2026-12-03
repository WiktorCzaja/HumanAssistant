import re

from modules.backup_key_protection import (
    validate_backup_key
)


def create_recovery_code(key):

    validate_backup_key(key)

    text = key.hex().upper()

    return "-".join(
        text[i:i + 8]
        for i in range(0, len(text), 8)
    )


def recover_backup_key(code):

    if not isinstance(code, str):
        raise ValueError("Nieprawidlowy kod odzyskiwania.")

    text = re.sub(r"[\s-]", "", code).upper()

    if not re.fullmatch(r"[0-9A-F]{64}", text):
        raise ValueError("Nieprawidlowy kod odzyskiwania.")

    return validate_backup_key(bytes.fromhex(text))

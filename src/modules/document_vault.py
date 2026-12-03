import secrets
import hmac

from modules.document_crypto import (
    generate_key,
    generate_salt,
    derive_key,
    encrypt_data,
    decrypt_data
)

from modules.document_security_config import (
    MIN_PASSWORD_LENGTH,
    RECOVERY_KEY_BYTES
)


PASSWORD_CONTEXT = b"vault-password-v1"
RECOVERY_CONTEXT = b"vault-recovery-v1"


def validate_password(password):

    if not isinstance(password, str):
        raise ValueError("Nieprawidlowe haslo.")

    if len(password) < MIN_PASSWORD_LENGTH:
        raise ValueError(
            "Haslo musi zawierac minimum 12 znakow."
        )


def generate_recovery_key():

    return secrets.token_bytes(RECOVERY_KEY_BYTES)


def format_recovery_key(key):

    if len(key) != RECOVERY_KEY_BYTES:
        raise ValueError("Nieprawidlowy klucz odzyskiwania.")

    value = key.hex().upper()

    return "-".join(
        value[i:i + 8]
        for i in range(0, len(value), 8)
    )


def parse_recovery_key(value):

    try:
        key = bytes.fromhex(value.replace("-", ""))
    except (ValueError, AttributeError):
        raise ValueError(
            "Nieprawidlowy klucz odzyskiwania."
        ) from None

    if len(key) != RECOVERY_KEY_BYTES:
        raise ValueError("Nieprawidlowy klucz odzyskiwania.")

    return key


def create_vault(password):

    validate_password(password)

    master_key = generate_key()
    recovery_key = generate_recovery_key()

    salt = generate_salt()
    password_key = derive_key(password, salt)

    settings = {
        "version": 1,
        "key_check": create_key_check(master_key),
        "salt": salt,
        "password_wrapped_key": encrypt_data(
            master_key,
            password_key,
            PASSWORD_CONTEXT
        ),
        "recovery_wrapped_key": encrypt_data(
            master_key,
            recovery_key,
            RECOVERY_CONTEXT
        )
    }

    return settings, master_key, format_recovery_key(
        recovery_key
    )


def unlock_vault(password, settings):

    if settings["version"] != 1:
        raise ValueError("Nieobslugiwana wersja sejfu.")

    password_key = derive_key(
        password,
        settings["salt"]
    )

    master_key = decrypt_data(
        settings["password_wrapped_key"],
        password_key,
        PASSWORD_CONTEXT
    )

    require_valid_master_key(master_key, settings)

    return master_key


def recover_vault(recovery_code, settings):

    if settings["version"] != 1:
        raise ValueError("Nieobslugiwana wersja sejfu.")

    recovery_key = parse_recovery_key(recovery_code)

    master_key = decrypt_data(
        settings["recovery_wrapped_key"],
        recovery_key,
        RECOVERY_CONTEXT
    )

    require_valid_master_key(master_key, settings)

    return master_key


def rewrap_password(master_key, new_password, settings):

    require_valid_master_key(master_key, settings)

    validate_password(new_password)

    salt = generate_salt()
    password_key = derive_key(new_password, salt)

    updated = dict(settings)

    updated["salt"] = salt

    updated["password_wrapped_key"] = encrypt_data(
        master_key,
        password_key,
        PASSWORD_CONTEXT
    )

    return updated


def change_password(old_password, new_password, settings):

    master_key = unlock_vault(
        old_password, settings
    )

    return rewrap_password(
        master_key, new_password, settings
    )


def reset_password(recovery_code, new_password, settings):

    master_key = recover_vault(
        recovery_code, settings
    )

    return rewrap_password(
        master_key, new_password, settings
    )


KEY_CHECK_CONTEXT = b"vault-key-check-v1"
KEY_CHECK_VALUE = b"HumanAssistant-Vault-Key-Check-v1"


def create_key_check(master_key):

    return encrypt_data(
        KEY_CHECK_VALUE,
        master_key,
        KEY_CHECK_CONTEXT
    )


def verify_master_key(master_key, encrypted_check):

    from cryptography.exceptions import InvalidTag

    if not isinstance(encrypted_check, bytes):
        return False

    if not isinstance(master_key, bytes):
        return False

    if len(master_key) != 32:
        return False

    try:

        result = decrypt_data(
            encrypted_check,
            master_key,
            KEY_CHECK_CONTEXT
        )

        return hmac.compare_digest(
            result,
            KEY_CHECK_VALUE
        )

    except (InvalidTag, ValueError, TypeError):

        return False


def require_valid_master_key(master_key, settings):

    if settings.get("version") != 1:
        raise ValueError("Nieobslugiwana wersja sejfu.")

    if not verify_master_key(
        master_key,
        settings.get("key_check")
    ):
        raise ValueError(
            "Nieprawidlowy klucz glowny lub uszkodzony sejf."
        )

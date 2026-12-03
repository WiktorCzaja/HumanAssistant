import os

from argon2.low_level import hash_secret_raw, Type
from cryptography.hazmat.primitives.ciphers.aead import AESGCM


KEY_SIZE = 32
SALT_SIZE = 32
NONCE_SIZE = 12

ARGON2_MEMORY = 65536
ARGON2_TIME = 3
ARGON2_PARALLELISM = 4

FORMAT_HEADER = b"HADOC\x01"


def generate_key():

    return AESGCM.generate_key(bit_length=256)


def generate_salt():

    return os.urandom(SALT_SIZE)


def derive_key(password, salt):

    if not isinstance(password, str) or not password:
        raise ValueError("Haslo nie moze byc puste.")

    if len(salt) != SALT_SIZE:
        raise ValueError("Nieprawidlowa dlugosc soli.")

    return hash_secret_raw(
        secret=password.encode("utf-8"),
        salt=salt,
        time_cost=ARGON2_TIME,
        memory_cost=ARGON2_MEMORY,
        parallelism=ARGON2_PARALLELISM,
        hash_len=KEY_SIZE,
        type=Type.ID,
        version=19
    )


def encrypt_data(data, key, context=b""):

    if not isinstance(data, bytes):
        raise TypeError("Dane musza miec format bytes.")

    if len(key) != KEY_SIZE:
        raise ValueError("Nieprawidlowa dlugosc klucza.")

    nonce = os.urandom(NONCE_SIZE)

    encrypted = AESGCM(key).encrypt(
        nonce,
        data,
        FORMAT_HEADER + context
    )

    return FORMAT_HEADER + nonce + encrypted


def decrypt_data(data, key, context=b""):

    if len(key) != KEY_SIZE:
        raise ValueError("Nieprawidlowa dlugosc klucza.")

    if not data.startswith(FORMAT_HEADER):
        raise ValueError("Nieznany format dokumentu.")

    offset = len(FORMAT_HEADER)

    if len(data) < offset + NONCE_SIZE + 16:
        raise ValueError("Uszkodzony dokument.")

    nonce = data[offset:offset + NONCE_SIZE]
    encrypted = data[offset + NONCE_SIZE:]

    return AESGCM(key).decrypt(
        nonce,
        encrypted,
        FORMAT_HEADER + context
    )

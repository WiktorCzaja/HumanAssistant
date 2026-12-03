import json
from uuid import uuid4

from modules.document_crypto import (
    encrypt_data,
    decrypt_data
)

from modules.document_metadata import validate_metadata
from modules.document_vault import require_valid_master_key

from modules.document_security_config import MAX_DOCUMENT_SIZE

from contextlib import closing

from modules.database import get_connection
from modules.health_repository import init_health


def init_documents():

    init_health()

    with closing(get_connection()) as conn:

        with conn:

            conn.execute("BEGIN IMMEDIATE")

            version = conn.execute(
                "PRAGMA user_version"
            ).fetchone()[0]

            if version > 9:
                raise RuntimeError(
                    "Nieobslugiwana wersja bazy danych."
                )

            conn.execute("""
                CREATE TABLE IF NOT EXISTS document_vault (
                    id INTEGER PRIMARY KEY
                        CHECK(id = 1),

                    version INTEGER NOT NULL
                        CHECK(version = 1),

                    salt BLOB NOT NULL
                        CHECK(length(salt) = 32),

                    password_wrapped_key BLOB NOT NULL
                        CHECK(length(password_wrapped_key) = 66),

                    recovery_wrapped_key BLOB NOT NULL
                        CHECK(length(recovery_wrapped_key) = 66)
                )
            """)

            conn.execute("""
                CREATE TABLE IF NOT EXISTS documents (
                    id TEXT PRIMARY KEY NOT NULL,

                    vault_id INTEGER NOT NULL DEFAULT 1
                        CHECK(vault_id = 1),

                    encrypted_metadata BLOB NOT NULL
                        CHECK(length(encrypted_metadata) >= 34),

                    encrypted_content BLOB NOT NULL
                        CHECK(length(encrypted_content) >= 34),

                    FOREIGN KEY(vault_id)
                        REFERENCES document_vault(id)
                        ON DELETE RESTRICT
                )
            """)

            if version < 8:

                vault_count = conn.execute(
                    "SELECT COUNT(*) FROM document_vault"
                ).fetchone()[0]

                document_count = conn.execute(
                    "SELECT COUNT(*) FROM documents"
                ).fetchone()[0]

                if vault_count or document_count:
                    raise RuntimeError(
                        "Migracja wymaga pustego sejfu."
                    )

                conn.execute("""
                    ALTER TABLE document_vault
                    ADD COLUMN key_check BLOB
                    NOT NULL DEFAULT X''
                    CHECK(length(key_check) = 67)
                """)

                conn.execute("PRAGMA user_version = 8")



def get_vault_settings():

    with closing(get_connection()) as conn:

        row = conn.execute("""
            SELECT
                version,
                salt,
                password_wrapped_key,
                recovery_wrapped_key,
                key_check
            FROM document_vault
            WHERE id = 1
        """).fetchone()

        return dict(row) if row else None


def vault_exists():

    return get_vault_settings() is not None


def save_vault_settings(settings):

    with closing(get_connection()) as conn:

        with conn:

            conn.execute("""
                INSERT INTO document_vault (
                    id,
                    version,
                    salt,
                    password_wrapped_key,
                    recovery_wrapped_key,
                    key_check
                )
                VALUES (1, ?, ?, ?, ?, ?)
            """, (
                settings["version"],
                settings["salt"],
                settings["password_wrapped_key"],
                settings["recovery_wrapped_key"],
                settings["key_check"]
            ))


def update_vault_settings(previous, updated):

    if updated["key_check"] != previous["key_check"]:
        raise ValueError(
            "Nie mozna zmienic znacznika kontrolnego."
        )

    if updated["version"] != previous["version"]:
        raise ValueError("Nieprawidlowa wersja sejfu.")

    if (
        updated["recovery_wrapped_key"]
        != previous["recovery_wrapped_key"]
    ):
        raise ValueError(
            "Nie mozna zmienic klucza odzyskiwania."
        )

    with closing(get_connection()) as conn:

        with conn:

            cursor = conn.execute("""
                UPDATE document_vault
                SET salt = ?,
                    password_wrapped_key = ?
                WHERE id = 1
                    AND version = ?
                    AND salt = ?
                    AND password_wrapped_key = ?
                    AND recovery_wrapped_key = ?
                    AND key_check = ?
            """, (
                updated["salt"],
                updated["password_wrapped_key"],
                previous["version"],
                previous["salt"],
                previous["password_wrapped_key"],
                previous["recovery_wrapped_key"],
                previous["key_check"]
            ))

            if cursor.rowcount != 1:
                raise RuntimeError(
                    "Konfiguracja sejfu zostala zmieniona."
                )



def require_document_access(conn, master_key):

    row = conn.execute("""
        SELECT version, key_check
        FROM document_vault
        WHERE id = 1
    """).fetchone()

    if row is None:
        raise ValueError("Sejf nie zostal utworzony.")

    require_valid_master_key(master_key, dict(row))


def document_context(document_id, purpose):

    return (
        "document-v1:" + document_id + ":" + purpose
    ).encode("ascii")


def add_document(
    master_key,
    content,
    title,
    category,
    document_date,
    original_filename,
    description=""
):

    if not isinstance(content, bytes):
        raise ValueError("Nieprawidłowa zawartość dokumentu.")

    if not content:
        raise ValueError("Dokument jest pusty.")

    if len(content) > MAX_DOCUMENT_SIZE:
        raise ValueError("Dokument przekracza limit 50 MiB.")

    metadata = validate_metadata(
        title=title,
        category=category,
        document_date=document_date,
        original_filename=original_filename,
        description=description
    )

    metadata["size"] = len(content)

    document_id = uuid4().hex

    encrypted_metadata = encrypt_data(
        json.dumps(
            metadata,
            ensure_ascii=False
        ).encode("utf-8"),
        master_key,
        document_context(document_id, "metadata")
    )

    encrypted_content = encrypt_data(
        content,
        master_key,
        document_context(document_id, "content")
    )

    with closing(get_connection()) as conn:

        with conn:

            conn.execute("BEGIN IMMEDIATE")

            require_document_access(conn, master_key)

            conn.execute("""
                INSERT INTO documents (
                    id,
                    encrypted_metadata,
                    encrypted_content
                )
                VALUES (?, ?, ?)
            """, (
                document_id,
                encrypted_metadata,
                encrypted_content
            ))

    return document_id


def decode_metadata(document_id, encrypted, master_key):

    raw = decrypt_data(
        encrypted,
        master_key,
        document_context(document_id, "metadata")
    )

    metadata = json.loads(raw.decode("utf-8"))
    metadata["id"] = document_id

    return metadata


def get_documents(master_key):

    with closing(get_connection()) as conn:

        conn.execute("BEGIN")

        require_document_access(conn, master_key)

        rows = conn.execute("""
            SELECT id, encrypted_metadata
            FROM documents
        """)

        documents = [
            decode_metadata(
                row["id"],
                row["encrypted_metadata"],
                master_key
            )
            for row in rows
        ]

    return sorted(
        documents,
        key=lambda item: (
            item["document_date"],
            item["id"]
        ),
        reverse=True
    )


def get_document_metadata(document_id, master_key):

    with closing(get_connection()) as conn:

        conn.execute("BEGIN")

        require_document_access(conn, master_key)

        row = conn.execute("""
            SELECT encrypted_metadata
            FROM documents
            WHERE id = ?
        """, (document_id,)).fetchone()

    if row is None:
        return None

    return decode_metadata(
        document_id,
        row["encrypted_metadata"],
        master_key
    )


def get_document_content(document_id, master_key):

    with closing(get_connection()) as conn:

        conn.execute("BEGIN")

        require_document_access(conn, master_key)

        row = conn.execute("""
            SELECT encrypted_content
            FROM documents
            WHERE id = ?
        """, (document_id,)).fetchone()

    if row is None:
        return None

    return decrypt_data(
        row["encrypted_content"],
        master_key,
        document_context(document_id, "content")
    )



def update_document(
    document_id,
    master_key,
    title,
    category,
    document_date,
    description=""
):

    with closing(get_connection()) as conn:

        with conn:

            conn.execute("BEGIN IMMEDIATE")

            require_document_access(conn, master_key)

            row = conn.execute("""
                SELECT encrypted_metadata
                FROM documents
                WHERE id = ?
            """, (document_id,)).fetchone()

            if row is None:
                return False

            previous = decode_metadata(
                document_id,
                row["encrypted_metadata"],
                master_key
            )

            metadata = validate_metadata(
                title=title,
                category=category,
                document_date=document_date,
                original_filename=previous["original_filename"],
                description=description
            )

            metadata["size"] = previous["size"]

            encrypted_metadata = encrypt_data(
                json.dumps(
                    metadata,
                    ensure_ascii=False
                ).encode("utf-8"),
                master_key,
                document_context(document_id, "metadata")
            )

            cursor = conn.execute("""
                UPDATE documents
                SET encrypted_metadata = ?
                WHERE id = ?
            """, (
                encrypted_metadata,
                document_id
            ))

            return cursor.rowcount == 1


def delete_document(document_id, master_key):

    with closing(get_connection()) as conn:

        with conn:

            conn.execute("BEGIN IMMEDIATE")

            require_document_access(conn, master_key)

            cursor = conn.execute("""
                DELETE FROM documents
                WHERE id = ?
            """, (document_id,))

            return cursor.rowcount == 1


if __name__ == "__main__":

    init_documents()


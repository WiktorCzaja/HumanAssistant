import json

from pathlib import Path


SCHEMA_PATH = Path(__file__).with_name(
    "backup_schema_v9.json"
)


def validate_schema(connection):

    expected = json.loads(
        SCHEMA_PATH.read_text(encoding="utf-8")
    )

    actual = [
        list(row) for row in connection.execute("""
            SELECT type, name, tbl_name, sql
            FROM sqlite_schema
            ORDER BY type, name
        """)
    ]

    if actual != expected:
        raise ValueError(
            "Struktura kopii jest niezgodna "
            "ze struktura Human Assistant."
        )

    return True

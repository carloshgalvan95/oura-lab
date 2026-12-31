"""DuckDB schema, upsert, and the sync log.

Each collection gets one table. A missing field is stored as NULL. The full
record is stored in ``raw`` with ``json.dumps(..., ensure_ascii=False)``.
"""

from __future__ import annotations

import json
import os
import re
from collections.abc import Mapping, Sequence
from datetime import date, datetime
from pathlib import Path

import duckdb

from oura_lab.endpoints import ENDPOINTS, Endpoint, Field

# ADR 0022: personal_info keeps only the id and the weight. These fields never land in a column
# or in the raw JSON.
PERSONAL_DROP = frozenset({"age", "height", "biological_sex", "email"})
PERSONAL_KEEP = frozenset({"id", "weight"})

_IDENT = re.compile(r"^[a-z][a-z0-9_]*$")

_SQL_TYPE = {
    "text": "VARCHAR",
    "int": "BIGINT",
    "float": "DOUBLE",
    "bool": "BOOLEAN",
    "date": "DATE",
    "json": "VARCHAR",
    "timestamp": "TIMESTAMP",
}


class StorageError(Exception):
    """Raised when local storage cannot be read or written."""


class SchemaError(StorageError):
    """Raised when a required table or column does not exist."""


def prepare_data_dir(path: Path) -> None:
    """Create the data directory and restrict it on POSIX.

    Args:
        path: The directory that holds the database, tokens, and lock.

    Raises:
        StorageError: When the directory cannot be created.
    """
    try:
        path.mkdir(parents=True, mode=0o700, exist_ok=True)
    except OSError:
        raise StorageError("data directory cannot be created") from None
    if os.name == "posix":
        os.chmod(path, 0o700)


def secure_database_files(path: Path) -> None:
    """Set mode 0600 on the database and its WAL when they exist.

    Args:
        path: The DuckDB file path.
    """
    if os.name != "posix":
        return
    if path.exists():
        os.chmod(path, 0o600)
    wal = Path(str(path) + ".wal")
    if wal.exists():
        os.chmod(wal, 0o600)


def connect(path: Path) -> duckdb.DuckDBPyConnection:
    """Open the DuckDB file and restrict permissions on POSIX.

    Args:
        path: The database file. Parent directories are created.

    Returns:
        An open connection.
    """
    prepare_data_dir(path.parent)
    connection = duckdb.connect(str(path))
    secure_database_files(path)
    return connection


def create_schema(connection: duckdb.DuckDBPyConnection) -> None:
    """Create collection tables and ``sync_log`` when they are absent.

    Args:
        connection: An open DuckDB connection.

    Raises:
        SchemaError: When a table or column is still missing after creation.
    """
    for endpoint in ENDPOINTS:
        connection.execute(_create_sql(endpoint))
        require_columns(connection, endpoint.name, _column_names(endpoint))
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS sync_log (
            run_at TIMESTAMP NOT NULL,
            endpoint VARCHAR NOT NULL,
            rows BIGINT NOT NULL,
            status VARCHAR NOT NULL,
            detail VARCHAR
        )
        """
    )
    require_columns(
        connection,
        "sync_log",
        ("run_at", "endpoint", "rows", "status", "detail"),
    )


def require_columns(
    connection: duckdb.DuckDBPyConnection,
    table: str,
    columns: Sequence[str],
) -> None:
    """Fail when ``table`` or any of ``columns`` is missing.

    Args:
        connection: An open DuckDB connection.
        table: The expected table name.
        columns: The expected column names.

    Raises:
        SchemaError: When the table or a column does not exist.
    """
    found = _existing_columns(connection, table)
    if not found:
        raise SchemaError(f"table {table} does not exist")
    for name in columns:
        if name not in found:
            raise SchemaError(f"table {table} is missing column {name}")


def optional_columns(
    connection: duckdb.DuckDBPyConnection,
    table: str,
    columns: Sequence[str],
) -> tuple[str, ...]:
    """Return the members of ``columns`` that ``table`` has, in the given order.

    Unlike ``require_columns`` this never raises: a missing table or column
    is simply absent from the result.

    Args:
        connection: An open DuckDB connection.
        table: The table to inspect.
        columns: Column names that may or may not exist.

    Returns:
        The names that exist.
    """
    found = _existing_columns(connection, table)
    return tuple(name for name in columns if name.lower() in found)


def upsert(
    connection: duckdb.DuckDBPyConnection,
    endpoint: Endpoint,
    records: Sequence[Mapping[str, object]],
    synced_at: datetime,
) -> int:
    """Insert or update ``records`` by primary key.

    Args:
        connection: An open DuckDB connection.
        endpoint: The collection being stored.
        records: Parsed records. A missing field stays NULL.
        synced_at: The timestamp written on every row.

    Returns:
        The number of records written.

    Raises:
        SchemaError: When the table or a column does not exist.
        StorageError: When a present value has the wrong type, or a record
            has no id and no timestamp to derive one.
    """
    if not records:
        return 0
    if endpoint.name == "personal_info":
        records = [_personal_record(record) for record in records]
    columns = _column_names(endpoint)
    require_columns(connection, endpoint.name, columns)
    rows = [_row(endpoint, record, synced_at) for record in records]
    quoted = ", ".join(_quote(name) for name in columns)
    placeholders = ", ".join("?" for _ in columns)
    assignments = ", ".join(
        f"{_quote(name)} = excluded.{_quote(name)}" for name in columns if name != "id"
    )
    sql = (
        f"INSERT INTO {_quote(endpoint.name)} ({quoted}) VALUES ({placeholders}) "
        f"ON CONFLICT (id) DO UPDATE SET {assignments}"
    )
    connection.executemany(sql, rows)
    if endpoint.name == "personal_info":
        _clear_personal_fields(connection)
    return len(rows)


def _personal_record(record: Mapping[str, object]) -> dict[str, object]:
    """Return a personal_info record that keeps only the id and the weight."""
    return {key: value for key, value in record.items() if key in PERSONAL_KEEP}


def _clear_personal_fields(connection: duckdb.DuckDBPyConnection) -> None:
    """Null any dropped personal_info column that an older warehouse still has."""
    present = _existing_columns(connection, "personal_info")
    dropped = [name for name in sorted(PERSONAL_DROP) if name in present]
    if not dropped:
        return
    assignments = ", ".join(f"{_quote(name)} = NULL" for name in dropped)
    connection.execute(f'UPDATE "personal_info" SET {assignments}')


def insert_sync_log(
    connection: duckdb.DuckDBPyConnection,
    *,
    run_at: datetime,
    endpoint: str,
    rows: int,
    status: str,
    detail: str | None,
) -> None:
    """Append one ``sync_log`` row.

    Args:
        connection: An open DuckDB connection.
        run_at: The run timestamp.
        endpoint: The collection name, or ``_run``.
        rows: The number of records written.
        status: The outcome name.
        detail: A short note, or None.

    Raises:
        SchemaError: When ``sync_log`` or a column does not exist.
    """
    require_columns(
        connection,
        "sync_log",
        ("run_at", "endpoint", "rows", "status", "detail"),
    )
    connection.execute(
        """
        INSERT INTO sync_log (run_at, endpoint, rows, status, detail)
        VALUES (?, ?, ?, ?, ?)
        """,
        [run_at, endpoint, rows, status, detail],
    )


def min_date(
    connection: duckdb.DuckDBPyConnection,
    table: str,
    column: str,
) -> date | None:
    """Return the earliest stored day in ``table.column``.

    Args:
        connection: An open DuckDB connection.
        table: The collection table.
        column: A date column that must exist.

    Returns:
        The minimum day, or None when the table has no rows.

    Raises:
        SchemaError: When the table or column does not exist.
        StorageError: When the stored value is not a date.
    """
    require_columns(connection, table, (column,))
    row = connection.execute(f"SELECT MIN({_quote(column)}) FROM {_quote(table)}").fetchone()
    if row is None or row[0] is None:
        return None
    value = row[0]
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    raise StorageError(f"table {table} has an invalid day")


def canonical_json(record: Mapping[str, object]) -> str:
    """Serialize ``record`` the way the ``raw`` column stores it.

    Args:
        record: The original parsed record.

    Returns:
        JSON text with non-ASCII characters left intact.

    Raises:
        StorageError: When the record cannot be serialized.
    """
    try:
        return json.dumps(record, ensure_ascii=False)
    except TypeError:
        raise StorageError("record is not valid json") from None


def derive_id(record: Mapping[str, object]) -> str:
    """Return the record id, or a deterministic id when it has none.

    Args:
        record: The parsed record.

    Returns:
        The id string. A missing id becomes ``timestamp|source``, then
        ``timestamp|type``, then ``timestamp``.

    Raises:
        StorageError: When the id is the wrong type, or no timestamp exists.
    """
    present = record.get("id")
    if isinstance(present, str):
        if present != "":
            return present
    elif present is not None:
        raise StorageError("field id has an invalid type")
    timestamp = record.get("timestamp")
    if not isinstance(timestamp, str) or timestamp == "":
        raise StorageError("record has no id and no timestamp")
    source = record.get("source")
    if isinstance(source, str) and source != "":
        return f"{timestamp}|{source}"
    kind = record.get("type")
    if isinstance(kind, str) and kind != "":
        return f"{timestamp}|{kind}"
    return timestamp


def _row(
    endpoint: Endpoint,
    record: Mapping[str, object],
    synced_at: datetime,
) -> list[object]:
    fields = {item.name: item for item in endpoint.fields}
    values: list[object] = []
    for name in _column_names(endpoint):
        if name == "id":
            values.append(derive_id(record))
        elif name == "raw":
            values.append(canonical_json(record))
        elif name == "synced_at":
            values.append(synced_at)
        else:
            values.append(_convert(fields[name], record))
    return values


def _convert(field: Field, record: Mapping[str, object]) -> object:
    if field.name not in record or record[field.name] is None:
        return None
    value = record[field.name]
    if field.type_name == "text":
        if isinstance(value, str):
            return value
        raise StorageError(f"field {field.name} has an invalid type")
    if field.type_name == "int":
        if isinstance(value, bool) or not isinstance(value, int):
            raise StorageError(f"field {field.name} has an invalid type")
        return value
    if field.type_name == "float":
        if isinstance(value, bool) or not isinstance(value, int | float):
            raise StorageError(f"field {field.name} has an invalid type")
        return float(value)
    if field.type_name == "bool":
        if not isinstance(value, bool):
            raise StorageError(f"field {field.name} has an invalid type")
        return value
    if field.type_name == "date":
        if not isinstance(value, str):
            raise StorageError(f"field {field.name} has an invalid type")
        try:
            return date.fromisoformat(value)
        except ValueError:
            raise StorageError(f"field {field.name} has an invalid date") from None
    if field.type_name == "json":
        try:
            return json.dumps(value, ensure_ascii=False)
        except TypeError:
            raise StorageError(f"field {field.name} has an invalid type") from None
    raise StorageError(f"field {field.name} has an invalid type")


def _column_names(endpoint: Endpoint) -> tuple[str, ...]:
    names = [field.name for field in endpoint.fields]
    if "id" not in names:
        names.insert(0, "id")
    names.append("raw")
    names.append("synced_at")
    return tuple(names)


def _create_sql(endpoint: Endpoint) -> str:
    parts: list[str] = []
    for name in _column_names(endpoint):
        if name == "id":
            sql_type = "VARCHAR"
            parts.append(f"{_quote(name)} {sql_type} PRIMARY KEY")
            continue
        if name == "raw":
            sql_type = "VARCHAR"
        elif name == "synced_at":
            sql_type = "TIMESTAMP"
        else:
            field = next(item for item in endpoint.fields if item.name == name)
            sql_type = _SQL_TYPE[field.type_name]
        parts.append(f"{_quote(name)} {sql_type}")
    body = ", ".join(parts)
    return f"CREATE TABLE IF NOT EXISTS {_quote(endpoint.name)} ({body})"


def _existing_columns(connection: duckdb.DuckDBPyConnection, table: str) -> set[str]:
    rows = connection.execute(
        """
        SELECT column_name
        FROM information_schema.columns
        WHERE table_schema = 'main' AND lower(table_name) = ?
        """,
        [table.lower()],
    ).fetchall()
    found: set[str] = set()
    for row in rows:
        name = row[0]
        if isinstance(name, str):
            found.add(name.lower())
    return found


def _quote(name: str) -> str:
    if _IDENT.fullmatch(name) is None:
        raise SchemaError(f"invalid column name: {name}")
    return f'"{name}"'

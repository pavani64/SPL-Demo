"""Write raw snapshots and manage transactional SQLite output."""

from datetime import date, datetime, timezone
import json
import sqlite3

from .extract import SQL_DIR


def connect_target(path):
    return sqlite3.connect(path, timeout=30)


def initialise(target):
    target.executescript((SQL_DIR / "schema.sql").read_text(encoding="utf-8"))
    target.executescript((SQL_DIR / "reporting.sql").read_text(encoding="utf-8"))


def utc_now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def start_run(target):
    with target:
        return target.execute(
            "INSERT INTO pipeline_run (started_at, status) VALUES (?, 'running')",
            (utc_now(),),
        ).lastrowid


def finish_run(target, run_id, status, counts, error=None):
    target.execute(
        """
        UPDATE pipeline_run
        SET finished_at = ?, status = ?, counts = ?, error = ?
        WHERE run_id = ?
        """,
        (utc_now(), status, json.dumps(counts), error, run_id),
    )


def prepare_row(row):
    """Convert dates to text so SQLite can store them."""
    values = []
    for value in row:
        if isinstance(value, date):
            value = value.isoformat()
        values.append(value)
    return values


def load_table(target, table, columns, batches):
    # Read the target column names without fetching any rows.
    cursor = target.execute(f"SELECT * FROM {table} LIMIT 0")
    target_columns = []
    for column in cursor.description:
        target_columns.append(column[0])
    if columns != tuple(target_columns):
        raise ValueError(
            f"Unexpected columns for {table}: expected {tuple(target_columns)}, "
            f"received {columns}"
        )

    target.execute(f"DELETE FROM {table}")
    # SQLite takes one ? for each value in the row.
    placeholders = ", ".join(["?"] * len(columns))
    statement = f"INSERT INTO {table} VALUES ({placeholders})"
    count = 0
    for batch in batches:
        prepared_rows = []
        for row in batch:
            prepared_rows.append(prepare_row(row))
        target.executemany(statement, prepared_rows)
        count += len(prepared_rows)
    return count

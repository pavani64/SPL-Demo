"""Orchestrate extraction, raw loading, validation and publication."""

import argparse
from contextlib import closing
from pathlib import Path
import sys

from dotenv import load_dotenv

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from Ingestion.extract import TABLES, connect_source, extract_table
from Ingestion.load import connect_target, finish_run, initialise, load_table, start_run
from Ingestion.transform import validate


def run(database):
    with closing(connect_target(database)) as target_connection:
        initialise(target_connection)
        run_id = start_run(target_connection)
        counts = {}
        try:
            with target_connection:
                target_connection.execute("BEGIN IMMEDIATE")
                with closing(connect_source()) as source:
                    for table in TABLES:
                        with extract_table(source, table) as (columns, batches):
                            counts[table] = load_table(target_connection, table, columns, batches)
                counts.update(validate(target_connection))
                finish_run(target_connection, run_id, "succeeded", counts)
        except Exception as error:
            with target_connection:
                finish_run(target_connection, run_id, "failed", counts, str(error))
            raise

    return run_id, counts


def main():
    parser = argparse.ArgumentParser(description="Refresh the local Shielded Patient List database.")
    parser.add_argument("--output", type=Path, default=Path("spl.sqlite"), help="Output SQLite database")
    args = parser.parse_args()
    try:
        load_dotenv()
        run_id, counts = run(args.output)
    except Exception as error:
        print(f"SPL refresh failed: {error}", file=sys.stderr)
        return 1

    processed = ", ".join(f"{name}={count}" for name, count in counts.items())
    print(f"SPL run {run_id} succeeded. Output: {args.output}. Processed: {processed}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

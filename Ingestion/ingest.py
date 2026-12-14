"""Stream source tables into the local SQLite database."""

from contextlib import closing

from .extract import TABLES, connect_source, extract_table
from .load import load_table


def extract_and_load_tables(target_connection, counts):
    """Load each source table and record its count once loading completes."""
    with closing(connect_source()) as source:
        for table in TABLES:
            with extract_table(source, table) as (columns, batches):
                counts[table] = load_table(target_connection, table, columns, batches)

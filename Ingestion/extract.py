"""Read explicitly projected source tables in bounded batches."""

from contextlib import closing, contextmanager
import os
from pathlib import Path

SQL_DIR = Path(__file__).resolve().parents[1] / "sql"
TABLES = ("gp_practice", "disease", "spl_rule", "submission", "extract_row")
BATCH_SIZE = 1000


def connect_source():
    connection_string = os.environ.get("AZURE_SQL_CONNECTION_STRING")
    if not connection_string:
        raise ValueError("Set AZURE_SQL_CONNECTION_STRING to the encrypted Azure SQL connection string.")

    import pyodbc

    return pyodbc.connect(connection_string, timeout=30)


@contextmanager
def extract_table(source, table):
    query = (SQL_DIR / "source" / f"{table}.sql").read_text(encoding="utf-8")
    print('Query is:', query)
    with closing(source.cursor()) as cursor:
        cursor.execute(query)
        columns = tuple(column[0] for column in cursor.description)

        def batches():
            while rows := cursor.fetchmany(BATCH_SIZE):
                yield rows

       
        yield columns, batches()

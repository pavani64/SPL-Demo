# Shielded Patient List pipeline

The pipeline reads five source tables from Azure SQL, validates the weekly extracts, and writes a local SQLite database. Run it from the project root with Python 3.11 or later. The pipeline uses Python's built-in `sqlite3` module.

## Setup and run

Install Microsoft ODBC Driver 18 for SQL Server and an ODBC driver manager appropriate to your operating system. On macOS and Linux, the driver manager is typically unixODBC. Then install the Python dependencies.

```sh
python -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
```

On Windows PowerShell, activate with `.venv\Scripts\Activate.ps1`. Set `AZURE_SQL_CONNECTION_STRING` in your shell or in a `.env` file at the project root. The pipeline loads `.env` at startup and gives existing environment variables precedence. The connection string should specify the assessment database directly and enable encryption with certificate verification. For SQL authentication, use this template with your own values.

```text
Driver={ODBC Driver 18 for SQL Server};Server=tcp:<server>,1433;Database=<databasename>;UID=<user>;PWD=<password>;Encrypt=yes;TrustServerCertificate=no;
```

The machine running the pipeline needs network access to the Azure SQL endpoint on TCP port 1433. The configured account needs read access to the five source tables.

Run the full refresh from the project root using `Ingestion.pipeline`, the command-line entry point.

```sh
python -m Ingestion.pipeline
```

`Ingestion/pipeline.py` handles command-line arguments, loads `.env`, and manages the refresh transaction and run status. It calls `Ingestion/ingest.py` to stream batches from Azure SQL into SQLite, then calls `Ingestion/transform.py` to validate the loaded data.

Output defaults to `spl.sqlite` in the current directory. The command prints the run ID and counts on success and returns a nonzero exit code with an error on failure. Use `--output` to choose a different file. The account running the pipeline needs write access to the output directory and to the database file if it already exists.

## Query the output

Open the output with a SQLite client, for example `sqlite3 -readonly spl.sqlite`. If you supplied `--output`, open that file instead.

- **Missing GP submissions**. Run the final `SELECT` in `sql/reporting.sql` with `:extract_date` set to the expected Sunday, for example `2022-01-16`. It lists practices that were open on that date and had no valid submission. This works even when every practice missed that week.
- **SPL patient count**. The current reporting SQL does not include this report. It would need to apply the SPL eligibility rules to validated rows from the latest submissions and count distinct NHS numbers for the selected week.

## Design decisions and findings

- **Extract**. `Ingestion/extract.py` reads explicit column lists in `sql/source/` using SELECT queries and bounded batches. The database account provided by the assessment is read-only.
- **Load**. The source data is assumed to be small enough for a full refresh on each run. `Ingestion/load.py` follows a truncate-and-reload pattern using `DELETE FROM` without a `WHERE` clause, then inserts the current source rows. This picks up corrections to previous weeks and prevents rows from accumulating across reruns. The deletes, inserts, validation results and successful audit update commit together. A failed refresh rolls back to the previous snapshot and records counts for the tables it finished reading.
- **Transform**. After loading, `Ingestion/transform.py` checks patient rows and GP submissions, including NHS number format and checksum. It records patient row errors in `rejected_extract_row` and submission issues, such as row-count mismatches, in `submission_issue`. The raw data stays available for review.
- **Resubmissions**. The latest receipt replaces the whole earlier submission for that practice and week. The highest submission ID breaks receipt timestamp ties. A declared row-count mismatch is flagged for review and the received rows still go through validation. Practice opening and closing dates are inclusive for submission coverage.
- **Submission history**. The raw SQLite tables hold the latest successful snapshot. Earlier submissions remain visible while Azure SQL retains them. If Azure SQL deletes or overwrites a submission, the previous version disappears from SQLite on the next successful refresh. Preserving that history would require keeping submission versions and their extract rows in append-only history tables outside the full refresh.
- **Observed data**. The local snapshot contained 161 submissions, two practice-weeks with repeat submissions, and one missing practice submission for 16 January. Of 21,318 received rows, 2,094 were rejected. There were 157 NHS number failures and 1,943 birth-date failures, with some rows failing both checks. The birth-date failures were concentrated in the 16 January extract.
- **Production considerations**. To reproduce previous results after source corrections, retain immutable, access-controlled source snapshots and version published runs. Agree a reporting calendar with the service team to automate checks for missing weeks, define which quality issues should block publication, and use a source-consistent snapshot if data can change during extraction.

## Future extension: incremental loading

Replace the full refresh with an incremental load to avoid reloading source data that has already been processed. If submissions are immutable, record the submission IDs loaded successfully and fetch only new submissions and their extract rows. Commit the new rows and the processed IDs together so a failed run can retry safely.

If the source allows corrections or deletions, use source change tracking to capture them, including changes to practices, diseases, and rules. Revalidate affected data and refresh the relevant weekly reports. If the source data is unchanged, there is no data to reload.


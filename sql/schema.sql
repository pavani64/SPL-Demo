CREATE TABLE IF NOT EXISTS gp_practice (
    practice_code TEXT PRIMARY KEY,
    practice_name TEXT,
    region TEXT,
    system_supplier TEXT,
    opened_date TEXT,
    closed_date TEXT
);

CREATE TABLE IF NOT EXISTS disease (
    disease_code INTEGER PRIMARY KEY,
    disease_name TEXT,
    disease_group_id INTEGER,
    disease_group_name TEXT
);

CREATE TABLE IF NOT EXISTS spl_rule (
    rule_id INTEGER PRIMARY KEY,
    disease_code INTEGER,
    min_age_years INTEGER,
    rule_description TEXT,
    effective_from TEXT,
    effective_to TEXT
);

CREATE TABLE IF NOT EXISTS submission (
    submission_id INTEGER PRIMARY KEY,
    practice_code TEXT,
    extract_date TEXT,
    submitted_at TEXT,
    row_count INTEGER
);

CREATE TABLE IF NOT EXISTS extract_row (
    extract_row_id INTEGER PRIMARY KEY,
    submission_id INTEGER,
    extract_date TEXT,
    practice_code TEXT,
    supplier_code TEXT,
    nhs_number TEXT,
    date_of_birth TEXT,
    sex TEXT,
    postcode TEXT,
    disease_code INTEGER,
    diagnosis_date TEXT
);

CREATE INDEX IF NOT EXISTS extract_row_submission ON extract_row (submission_id);

CREATE TABLE IF NOT EXISTS rejected_extract_row (
    extract_row_id INTEGER NOT NULL,
    reason TEXT NOT NULL,
    PRIMARY KEY (extract_row_id, reason)
);

CREATE TABLE IF NOT EXISTS submission_issue (
    submission_id INTEGER NOT NULL,
    reason TEXT NOT NULL,
    PRIMARY KEY (submission_id, reason)
);

CREATE TABLE IF NOT EXISTS pipeline_run (
    run_id INTEGER PRIMARY KEY,
    started_at TEXT NOT NULL,
    finished_at TEXT,
    status TEXT NOT NULL CHECK (status IN ('running', 'succeeded', 'failed')),
    counts TEXT,
    error TEXT
);

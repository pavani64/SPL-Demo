"""Validate raw extracts and keep a reason for every failed check."""

from datetime import date


def valid_nhs_number(number):
    if not number or len(number) != 10 or not number.isascii() or not number.isdigit():
        return False
    total = sum(int(digit) * weight for digit, weight in zip(number[:9], range(10, 1, -1)))
    check_digit = (11 - total % 11) % 11
    return check_digit == int(number[-1])


def parse_date(value):
    try:
        parsed = date.fromisoformat(value)
    except (TypeError, ValueError):
        return None
    return parsed if parsed.isoformat() == value else None


def row_rejections(rows):
    for row_id, number, dob, extract_date, sex, submission_match, practice, disease in rows:
        birth_date = parse_date(dob)
        week = parse_date(extract_date)
        checks = {
            "invalid_nhs_number": not valid_nhs_number(number),
            "invalid_date_of_birth": birth_date is None or (week is not None and birth_date > week),
            "invalid_extract_date": week is None or week.weekday() != 6,
            "invalid_sex": sex not in ("M", "F", "U"),
            "missing_or_mismatched_submission": submission_match is None,
            "unknown_practice": practice is None,
            "unknown_disease": disease is None,
        }
        for reason, failed in checks.items():
            if failed:
                yield row_id, reason


def validate(target):
    target.execute("DELETE FROM rejected_extract_row")
    target.execute("DELETE FROM submission_issue")
    rows = target.execute(
        """
        SELECT r.extract_row_id, r.nhs_number, r.date_of_birth, r.extract_date, r.sex,
               s.submission_id, p.practice_code, d.disease_code
        FROM extract_row AS r
        LEFT JOIN submission AS s ON s.submission_id = r.submission_id
            AND s.practice_code = r.practice_code AND s.extract_date = r.extract_date
        LEFT JOIN gp_practice AS p ON p.practice_code = r.practice_code
        LEFT JOIN disease AS d ON d.disease_code = r.disease_code
        """
    )
    target.executemany("INSERT INTO rejected_extract_row VALUES (?, ?)", row_rejections(rows))
    # insert row count missmatch
    target.execute(
            """
            INSERT INTO submission_issue
            SELECT s.submission_id, 'row_count_mismatch'
            FROM submission AS s
            WHERE s.row_count IS NULL OR s.row_count != (
                SELECT COUNT(*) FROM extract_row AS r WHERE r.submission_id = s.submission_id
            )
            """)
    # unknown practice 
    target.execute(
        """
        INSERT INTO submission_issue
        SELECT s.submission_id, 'unknown_practice'
        FROM submission AS s
        WHERE NOT EXISTS (SELECT 1 FROM gp_practice AS p WHERE p.practice_code = s.practice_code)
        """)
    # invalid extract
    target.execute(
            """
            INSERT INTO submission_issue
        SELECT s.submission_id, 'invalid_extract_date'
        FROM submission AS s
        WHERE strftime('%w', s.extract_date) IS NOT '0'
           OR date(s.extract_date, '+0 days') IS NOT s.extract_date
        """
    )
    return {
        "rejected_extract_rows": target.execute(
            "SELECT COUNT(DISTINCT extract_row_id) FROM rejected_extract_row"
        ).fetchone()[0],
        "submissions_with_issues": target.execute(
            "SELECT COUNT(DISTINCT submission_id) FROM submission_issue"
        ).fetchone()[0],
    }

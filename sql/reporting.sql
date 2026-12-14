BEGIN;



-- Use the latest valid submission for each practice and extract date.
CREATE VIEW IF NOT EXISTS latest_submission AS
SELECT submission_id, practice_code, extract_date, submitted_at, row_count
FROM (
    SELECT s.*, ROW_NUMBER() OVER (
        PARTITION BY s.practice_code, s.extract_date
        ORDER BY s.submitted_at DESC, s.submission_id DESC
    ) AS position
    FROM submission AS s
    WHERE NOT EXISTS (
        SELECT 1 FROM submission_issue AS i
        WHERE i.submission_id = s.submission_id AND i.reason IN ('unknown_practice', 'invalid_extract_date')
    )
)
WHERE position = 1;


-- The below query takes extract date as a parameter to check which GPs have failed to submit data for that date. 
--sample data for testing : 2022-01-16 where GP is missing submission
SELECT p.practice_code, p.practice_name, p.region
FROM gp_practice AS p
WHERE p.opened_date <= :extract_date
  AND (p.closed_date IS NULL OR p.closed_date >= :extract_date)
  AND NOT EXISTS (
      SELECT 1
      FROM latest_submission AS s
      WHERE s.practice_code = p.practice_code
        AND s.extract_date = :extract_date
  )
ORDER BY p.practice_code; 

COMMIT;
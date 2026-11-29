-- Decisions made:
    -- The database is rebuilt from the raw CSVs on every pipeline run (see src/database.py).
    -- Booleans are stored as INTEGER 0/1, so AVG(column) gives a rate directly.
    -- CHECK constraints repeat the cleaning rules, so bad data can't be loaded.


-- Tables -------------------------------------------------------------------------------

-- One row per county, with a flag for whether it is in the service area.
CREATE TABLE counties (
    county        TEXT    PRIMARY KEY,
    service_area  INTEGER NOT NULL CHECK (service_area IN (0, 1))
);

-- Previous and current applicants in one table, separated by cohort.
-- Only previous applicants have an admission decision.
CREATE TABLE applicants (
    user_id   INTEGER PRIMARY KEY,
    cohort    TEXT    NOT NULL CHECK (cohort IN ('previous', 'current')),
    county    TEXT    NOT NULL REFERENCES counties (county),
    rural     INTEGER NOT NULL CHECK (rural IN (0, 1)),
    admitted  INTEGER CHECK (admitted IN (0, 1)),
    CHECK ((cohort = 'previous') = (admitted IS NOT NULL))
);

-- One row per MCAT attempt. Scores must be within the valid range (472-528).
CREATE TABLE mcat_attempts (
    user_id         INTEGER NOT NULL REFERENCES applicants (user_id),
    attempt_number  INTEGER NOT NULL CHECK (attempt_number >= 1),
    mcat_score      INTEGER NOT NULL CHECK (mcat_score BETWEEN 472 AND 528),
    PRIMARY KEY (user_id, attempt_number)
);

-- Graduation outcomes for admitted students. Currently enrolled students are not included.
CREATE TABLE students (
    user_id    INTEGER PRIMARY KEY REFERENCES applicants (user_id),
    graduated  INTEGER NOT NULL CHECK (graduated IN (0, 1))
);

-- Record of each data-quality issue found during cleaning and how it was handled.
CREATE TABLE cleaning_log (
    log_id         INTEGER PRIMARY KEY AUTOINCREMENT,
    "table"        TEXT    NOT NULL,
    issue          TEXT    NOT NULL,
    action         TEXT    NOT NULL,
    rows_affected  INTEGER NOT NULL
);


-- Views --------------------------------------------------------------------------------

-- One row per person with first, last, highest and average score, number of attempts,
-- and change from first to last. Used to test which one best predicts graduation.
CREATE VIEW mcat_summary AS
WITH ranked AS (
    SELECT
        user_id,
        mcat_score,
        ROW_NUMBER() OVER (PARTITION BY user_id ORDER BY attempt_number ASC)  AS from_first,
        ROW_NUMBER() OVER (PARTITION BY user_id ORDER BY attempt_number DESC) AS from_last
    FROM mcat_attempts
),
per_person AS (
    SELECT
        user_id,
        COUNT(*)                                         AS mcat_attempts,
        MAX(CASE WHEN from_first = 1 THEN mcat_score END) AS mcat_first,
        MAX(CASE WHEN from_last  = 1 THEN mcat_score END) AS mcat_last,
        MAX(mcat_score)                                  AS mcat_max,
        AVG(mcat_score)                                  AS mcat_mean
    FROM ranked
    GROUP BY user_id
)
SELECT *, mcat_last - mcat_first AS mcat_change
FROM per_person;

-- Analysis-ready table with one row per applicant (previous and current).
-- admitted is NULL for current applicants.
-- graduated is NULL for anyone without an outcome (not admitted, or a current applicant).
CREATE VIEW analysis_dataset AS
SELECT
    a.user_id,
    a.cohort,
    a.county,
    c.service_area,
    a.rural,
    m.mcat_attempts,
    m.mcat_first,
    m.mcat_last,
    m.mcat_max,
    m.mcat_mean,
    m.mcat_change,
    a.admitted,
    s.graduated
FROM applicants a
JOIN counties          c USING (county)
LEFT JOIN mcat_summary m USING (user_id)
LEFT JOIN students     s USING (user_id);

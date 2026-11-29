-- Decisions made:
    -- Previous admits are a subset of previous applicants, so the two groups overlap on purpose.
    -- If current applicants look very different from past applicants, predictions for them are less reliable.
    -- Booleans are stored as 0/1, so AVG(column) gives the share of people with that flag.

-- What the output shows (from exports/query_results/applicant_pool_comparison.txt. Recheck if the pipeline says it changed):
    -- Current applicants look almost the same as previous applicants: 42.0% vs 41.6% rural, 50% in the
    -- service area, average first score 499.8 vs 499.6, and 2.54 vs 2.49 attempts.
    -- So patterns found in previous applicants should apply to the current pool.
    -- Previous admits are more often rural (45.5%) and from the service area (53.3%) than applicants overall.
    -- Admits had only a slightly higher first score (501.0 vs 499.6) but a much higher best score
    -- (508.3 vs 504.6), and took more attempts (2.83 vs 2.49). Admissions seem to favor best score over first score.

-- Compare current applicants with previous applicants and previous admits.
WITH applicant_pools AS (
    SELECT
        'Previous applicants' AS pool,
        1 AS sort_order,
        rural,
        service_area,
        mcat_first,
        mcat_max,
        mcat_attempts
    FROM analysis_dataset
    WHERE cohort = 'previous'

    UNION ALL

    SELECT
        'Previous admits',
        2,
        rural,
        service_area,
        mcat_first,
        mcat_max,
        mcat_attempts
    FROM analysis_dataset
    WHERE admitted = 1

    UNION ALL

    SELECT
        'Current applicants',
        3,
        rural,
        service_area,
        mcat_first,
        mcat_max,
        mcat_attempts
    FROM analysis_dataset
    WHERE cohort = 'current'
)

SELECT
    pool,
    COUNT(*) AS people,
    ROUND(AVG(rural), 3) AS share_rural,
    ROUND(AVG(service_area), 3) AS share_service_area,
    ROUND(AVG(mcat_first), 1) AS avg_first_score,
    ROUND(AVG(mcat_max), 1) AS avg_best_score,
    ROUND(AVG(mcat_attempts), 2) AS avg_attempts
FROM applicant_pools
-- sort_order keeps the pools in the order listed above instead of alphabetical.
GROUP BY
    pool,
    sort_order
ORDER BY sort_order;

-- Decisions made:
    -- Only students with a graduation outcome are included.
    -- Change is the last score minus the first score. People with one attempt always have a change of 0,
    -- so this measure is tied to number of attempts. Compare with graduation_by_attempts.
    -- Bands are uneven on purpose, so each one has enough students to give a stable rate.

-- What the output shows (from exports/query_results/graduation_by_mcat_change.txt. Recheck if the pipeline says it changed):
    -- Graduation rate rises with improvement: 52.1% with no improvement, 54.0% for +1 to +5,
    -- 76.6% for +6 to +10 and 90.3% for more than +10.
    -- The jump happens above +5. Small gains make little difference.
    -- 98 of the 240 students with no improvement took the MCAT only once.
    -- The other 142 retook it without improving and graduated at about 62% (worked out from this
    -- query and graduation_by_attempts). So retaking alone does not explain the pattern. Improving does.

-- Graduation rate by change in MCAT score from first to last attempt.
WITH banded AS (
    SELECT
        mcat_attempts,
        graduated,
        CASE
            WHEN mcat_change <= 0 THEN 1
            WHEN mcat_change <= 5 THEN 2
            WHEN mcat_change <= 10 THEN 3
            ELSE 4
        END AS band_order,
        CASE
            WHEN mcat_change <= 0 THEN 'No improvement'
            WHEN mcat_change <= 5 THEN '+1 to +5'
            WHEN mcat_change <= 10 THEN '+6 to +10'
            ELSE 'More than +10'
        END AS change_band
    FROM analysis_dataset
    WHERE graduated IS NOT NULL
)

SELECT
    change_band,
    COUNT(*) AS students,
    SUM(mcat_attempts = 1) AS single_attempt,
    ROUND(AVG(graduated), 3) AS graduation_rate
FROM banded
GROUP BY
    band_order,
    change_band
ORDER BY band_order;

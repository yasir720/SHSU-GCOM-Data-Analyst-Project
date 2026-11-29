-- Decisions made:
    -- Only students with a graduation outcome are included.
    -- Every MCAT measure from mcat_summary is shown, so they can be compared side by side.
    -- A measure that differs a lot between the two groups is a better candidate for predicting graduation.

-- What the output shows (from exports/query_results/mcat_measures_by_outcome.txt. Recheck if the pipeline says it changed):
    -- First-attempt scores are almost the same for both groups (501.1 for graduates vs 500.8).
    -- So first score alone tells us very little about who will graduate.
    -- The measures that include later attempts differ much more: last score (507.7 vs 502.6),
    -- best score (510.2 vs 504.5) and change from first to last (+6.6 vs +1.8).
    -- Graduates also took more attempts on average (3.11 vs 2.26).
    -- Improvement and best score are the strongest MCAT candidates for predicting graduation.

-- Average of each MCAT measure for students who graduated and students who did not.
SELECT
    CASE graduated
        WHEN 1 THEN 'Graduated'
        ELSE 'Did not graduate'
    END AS outcome,
    COUNT(*) AS students,
    ROUND(AVG(mcat_first), 1) AS avg_first_score,
    ROUND(AVG(mcat_last), 1) AS avg_last_score,
    ROUND(AVG(mcat_max), 1) AS avg_best_score,
    ROUND(AVG(mcat_mean), 1) AS avg_mean_score,
    ROUND(AVG(mcat_change), 1) AS avg_change,
    ROUND(AVG(mcat_attempts), 2) AS avg_attempts
FROM analysis_dataset
WHERE graduated IS NOT NULL
GROUP BY graduated
ORDER BY graduated;

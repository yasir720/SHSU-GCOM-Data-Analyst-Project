-- Decisions made:
    -- MCAT scores include both previous and current applicants.
    -- AVG(admitted) ignores NULLs, so the admission rate is among previous applicants only.
    -- If both groups score the same but are admitted at different rates, the difference comes from
    -- how admissions treat background, not from MCAT scores.

-- What the output shows (from exports/query_results/mcat_by_background.txt. Recheck if the pipeline says it changed):
    -- Rural and non-rural applicants have almost the same MCAT results: first score 500.0 vs 499.4,
    -- best score 504.8 vs 504.6, and 2.49 vs 2.50 attempts.
    -- Rural applicants are still admitted more often (48.1% vs 41.0%).
    -- So the higher admission rate comes from admission policy, not from stronger scores.
    -- pipeline_by_group shows rural students graduate at about the same rate, so the policy
    -- does not appear to cost graduation outcomes.

-- MCAT scores, attempts and admission rate for rural and non-rural applicants.
SELECT
    CASE rural
        WHEN 1 THEN 'Rural'
        ELSE 'Non-rural'
    END AS background,
    COUNT(*) AS applicants,
    ROUND(AVG(mcat_first), 1) AS avg_first_score,
    ROUND(AVG(mcat_max), 1) AS avg_best_score,
    ROUND(AVG(mcat_attempts), 2) AS avg_attempts,
    ROUND(AVG(admitted), 3) AS admission_rate
FROM analysis_dataset
GROUP BY rural
ORDER BY rural;

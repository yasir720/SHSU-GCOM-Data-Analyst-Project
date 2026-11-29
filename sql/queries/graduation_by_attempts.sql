-- Decisions made:
    -- Only students with a graduation outcome are included.
    -- First and best scores are shown side by side to see whether a retaker's improved score
    -- means the same thing as a first-attempt score.

-- What the output shows (from exports/query_results/graduation_by_attempts.txt. Recheck if the pipeline says it changed):
    -- Graduation rate rises with every extra attempt: 37.8% for one, 53.6% for two, 70.3% for three
    -- and 86.0% for four.
    -- Average first score does not rise with attempts. It drops slightly, from 503.9 to 500.1.
    -- Best score rises, from 503.9 to 511.2.
    -- So retakers do not start out stronger, but they graduate more often. Number of attempts or
    -- improvement may predict graduation better than any single score. This query can't show why.
    -- Four-attempt students are the largest group (236 of 659).

-- Graduation rate and average first and best MCAT scores by number of attempts.
SELECT
    mcat_attempts,
    COUNT(*) AS students,
    ROUND(AVG(graduated), 3) AS graduation_rate,
    ROUND(AVG(mcat_first), 1) AS avg_first_score,
    ROUND(AVG(mcat_max), 1) AS avg_best_score
FROM analysis_dataset
WHERE graduated IS NOT NULL
GROUP BY mcat_attempts
ORDER BY mcat_attempts;

-- Decisions made:
    -- Only students with a graduation outcome are included.
    -- First-attempt score is used because it is comparable across people, whatever their number of attempts.
    -- Scores are grouped in 5-point bands. Bands at the ends have few students, so their rates are less reliable.

-- What the output shows (from exports/query_results/graduation_by_mcat_band.txt. Recheck if the pipeline says it changed):
    -- There is no steady pattern between first-attempt score and graduation. The 490-494 band graduates
    -- at 79.4%, while the larger 495-499 and 500-504 bands sit at about 62-63%.
    -- The 510-514 band has the highest rate (93.3%, 30 students).
    -- The 485-489 (11 students) and 515-519 (1 student) bands are too small to draw conclusions from.
    -- First-attempt score on its own looks like a weak predictor of graduation. Compare with graduation_by_attempts.

-- Graduation rate by first-attempt MCAT score band.
WITH banded AS (
    SELECT
        -- mcat_first is an integer, so dividing by 5 rounds down to the start of the band.
        (mcat_first / 5) * 5 AS band_start,
        graduated
    FROM analysis_dataset
    WHERE graduated IS NOT NULL
)

SELECT
    band_start,
    band_start || '-' || (band_start + 4) AS score_band,
    COUNT(*) AS students,
    ROUND(AVG(graduated), 3) AS graduation_rate
FROM banded
GROUP BY band_start
ORDER BY band_start;

-- Decisions made:
    -- Only previous applicants are included, since current applicants have no admission decision yet.
    -- Best score is used because it appears to be what admissions decisions are based on
    -- (see applicant_pool_comparison).
    -- Scores are grouped in 5-point bands. Bands at the ends have few applicants, so their rates are less reliable.

-- What the output shows (from exports/query_results/admission_by_best_score_band.txt. Recheck if the pipeline says it changed):
    -- Admission follows best score very closely. Below 500, only 18 of 286 applicants were admitted (6.3%).
    -- The rate climbs from 28.0% at 500-504 to 56.6% at 505-509 and 81.0% at 510-514.
    -- Every applicant with a best score of 515 or above was admitted (79 of 79).
    -- Best score is also one of the measures that best separates graduates from non-graduates
    -- (see mcat_measures_by_outcome). So admissions already favor a useful measure.

-- Admission rate by best MCAT score band.
WITH banded AS (
    SELECT
        -- mcat_max is an integer, so dividing by 5 rounds down to the start of the band.
        (mcat_max / 5) * 5 AS band_start,
        admitted
    FROM analysis_dataset
    WHERE cohort = 'previous'
)

SELECT
    band_start,
    band_start || '-' || (band_start + 4) AS score_band,
    COUNT(*) AS applicants,
    SUM(admitted) AS admits,
    ROUND(AVG(admitted), 3) AS admission_rate
FROM banded
GROUP BY band_start
ORDER BY band_start;

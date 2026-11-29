-- Decisions made:
    -- Only previous applicants are included, since current applicants have no admission decision yet.
    -- AVG(graduated) ignores NULLs, so the graduation rate is among admitted students only.

-- What the output shows (from exports/query_results/outcomes_by_county.txt. Recheck if the pipeline says it changed):
    -- Admission rates are higher in service-area counties (Clarke 50.0%, Monroe 46.3%, Albany 44.6%)
    -- than outside it (Montgomery 42.3%, Gwinnett 40.9%, Worcester 39.8%).
    -- Graduation rates range from 62.9% (Montgomery) to 75.0% (Worcester).
    -- Service-area counties do not graduate at higher rates. Worcester and Gwinnett, both outside, rank 1st and 3rd.
    -- Worcester has the lowest admission rate and the highest graduation rate.
    -- Each county has only 100-120 students with an outcome, so the gaps may be due to chance. Not tested here.

-- Admission and graduation rates by county, highest graduation rate first.
SELECT
    county,
    service_area,
    COUNT(*) AS applicants,
    ROUND(AVG(admitted), 3) AS admission_rate,
    COUNT(graduated) AS students_with_outcome,
    ROUND(AVG(graduated), 3) AS graduation_rate
FROM analysis_dataset
WHERE cohort = 'previous'
GROUP BY
    county,
    service_area
ORDER BY graduation_rate DESC;

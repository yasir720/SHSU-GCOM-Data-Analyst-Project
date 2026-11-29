-- Decisions made:
    -- Only previous applicants are included, since current applicants have no admission decision yet.
    -- AVG(graduated) ignores NULLs, so the graduation rate is among admitted students only.
    -- Comparing the two rates shows whether a group is admitted less often than its graduation rate would justify.

-- What the output shows (from exports/query_results/pipeline_by_group.txt. Recheck if the pipeline says it changed):
    -- Admission rates differ a lot between groups, from 38.5% (non-rural, outside the service area)
    -- to 52.0% (rural, in the service area). Being rural and being in the service area each raise the rate.
    -- Graduation rates are nearly the same for every group, between 65.6% and 67.9%.
    -- So admitting rural and service-area applicants more often has not lowered graduation rates by much.
    -- The rural, in-service-area group is lowest, about 2 points below the others.
    -- Non-rural applicants outside the service area are admitted least often but graduate at the same rate as everyone else.

-- Admission and graduation rates by rural and service-area status.
SELECT
    CASE rural
        WHEN 1 THEN 'Rural'
        ELSE 'Non-rural'
    END AS background,
    CASE service_area
        WHEN 1 THEN 'In service area'
        ELSE 'Outside service area'
    END AS location,
    COUNT(*) AS applicants,
    SUM(admitted) AS admits,
    ROUND(AVG(admitted), 3) AS admission_rate,
    COUNT(graduated) AS students_with_outcome,
    ROUND(AVG(graduated), 3) AS graduation_rate
FROM analysis_dataset
WHERE cohort = 'previous'
GROUP BY
    rural,
    service_area
ORDER BY
    rural,
    service_area;

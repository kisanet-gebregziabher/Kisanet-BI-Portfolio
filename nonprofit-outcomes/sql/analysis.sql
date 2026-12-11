-- Named queries feeding the dashboard.

-- name: kpis
SELECT
    (SELECT COUNT(DISTINCT participant_id) FROM fact_enrollment)                             AS participants_served,
    ROUND(100.0 * SUM(exit_status = 'Completed') / SUM(exit_status <> 'Active'), 1)          AS completion_rate_pct,
    ROUND(100.0 * SUM(outcome_achieved = 1) / SUM(exit_status = 'Completed'), 1)             AS outcome_rate_completers_pct,
    ROUND(100.0 * AVG(attendance_rate), 1)                                                   AS avg_attendance_pct,
    (SELECT ROUND(SUM(amount), 0) FROM fact_gift)                                            AS total_raised
FROM v_enrollment;

-- name: program_scorecard
-- Exits in FY2024-FY2026. Cost per successful outcome = 3-year program cost / outcomes achieved.
WITH o AS (
    SELECT program_id, program_name,
           COUNT(*)                                                         AS exits,
           SUM(exit_status = 'Completed')                                   AS completed,
           SUM(outcome_achieved = 1)                                        AS outcomes,
           SUM(exit_status = 'Dropped' AND days_enrolled <= 30)             AS dropped_first_30d,
           ROUND(100.0 * AVG(attendance_rate), 1)                           AS attendance_pct
    FROM v_enrollment WHERE exit_status <> 'Active'
    GROUP BY 1, 2
), c AS (SELECT program_id, SUM(cost) AS cost FROM fact_program_cost GROUP BY 1)
SELECT o.program_name, o.exits,
       ROUND(100.0 * o.completed / o.exits, 1)          AS completion_pct,
       ROUND(100.0 * o.outcomes / o.exits, 1)           AS outcome_pct,
       ROUND(100.0 * o.dropped_first_30d / o.exits, 1)  AS early_dropout_pct,
       o.attendance_pct,
       ROUND(c.cost / NULLIF(o.outcomes, 0), 0)         AS cost_per_outcome
FROM o JOIN c USING (program_id)
ORDER BY cost_per_outcome;

-- name: attendance_vs_outcome
-- Completers only: how outcome rate moves with attendance
SELECT CASE WHEN attendance_rate >= 0.75 THEN '75%+'
            WHEN attendance_rate >= 0.50 THEN '50-74%'
            ELSE 'Under 50%' END                       AS attendance_band,
       COUNT(*)                                         AS completers,
       ROUND(100.0 * AVG(outcome_achieved), 1)          AS outcome_pct
FROM v_enrollment WHERE exit_status = 'Completed'
GROUP BY 1 ORDER BY MIN(attendance_rate);

-- name: retention_by_referral
SELECT referral_source,
       COUNT(*) AS exits,
       ROUND(100.0 * SUM(exit_status = 'Completed') / COUNT(*), 1) AS completion_pct
FROM v_enrollment WHERE exit_status <> 'Active'
GROUP BY 1 ORDER BY completion_pct DESC;

-- name: revenue_by_fy
SELECT fiscal_year, donor_type, ROUND(SUM(amount), 0) AS raised, COUNT(DISTINCT donor_id) AS donors
FROM v_gift GROUP BY 1, 2 ORDER BY 1, 2;

-- name: donor_retention
-- Share of the prior year's donors who gave again this year
WITH d AS (SELECT DISTINCT donor_id, donor_type, fiscal_year FROM v_gift)
SELECT prev.fiscal_year + 1 AS fiscal_year, prev.donor_type,
       COUNT(DISTINCT prev.donor_id)                                         AS prior_year_donors,
       ROUND(100.0 * COUNT(DISTINCT cur.donor_id) / COUNT(DISTINCT prev.donor_id), 1) AS retention_pct
FROM d prev
LEFT JOIN d cur ON cur.donor_id = prev.donor_id AND cur.fiscal_year = prev.fiscal_year + 1
WHERE prev.fiscal_year < 2026
GROUP BY prev.fiscal_year + 1, prev.donor_type
ORDER BY 1, 2;

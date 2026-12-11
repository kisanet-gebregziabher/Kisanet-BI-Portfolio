-- Named queries feeding the dashboard. Each block starts with "-- name: <id>".

-- name: kpis
WITH mm AS (SELECT COUNT(*) AS member_months FROM fact_enrollment)
SELECT
    (SELECT COUNT(DISTINCT member_id) FROM fact_enrollment)                         AS members,
    mm.member_months,
    COUNT(*)                                                                        AS claims,
    ROUND(SUM(paid_amount), 0)                                                      AS total_paid,
    ROUND(SUM(paid_amount) / mm.member_months, 2)                                   AS pmpm_paid,
    ROUND(100.0 * SUM(claim_status = 'Denied') / COUNT(*), 1)                       AS denial_rate_pct,
    ROUND(AVG(days_to_pay), 1)                                                      AS avg_days_to_pay
FROM v_claim, mm;

-- name: pmpm_by_month
-- Paid per member per month, by plan. Denominator = enrolled member-months for that plan and month.
WITH paid AS (
    SELECT service_month AS month, plan_type, SUM(paid_amount) AS paid
    FROM v_claim GROUP BY 1, 2
), mm AS (
    SELECT e.month, m.plan_type, COUNT(*) AS member_months
    FROM fact_enrollment e JOIN dim_member m USING (member_id)
    GROUP BY 1, 2
)
SELECT mm.month, mm.plan_type, ROUND(COALESCE(paid.paid, 0) / mm.member_months, 2) AS pmpm
FROM mm LEFT JOIN paid ON paid.month = mm.month AND paid.plan_type = mm.plan_type
ORDER BY mm.month, mm.plan_type;

-- name: denial_rate_by_quarter
SELECT service_quarter AS quarter,
       ROUND(100.0 * SUM(claim_status = 'Denied') / COUNT(*), 1)                                  AS all_claims_pct,
       ROUND(100.0 * SUM(claim_status = 'Denied' AND specialty = 'Imaging')
                   / NULLIF(SUM(specialty = 'Imaging'), 0), 1)                                    AS imaging_pct
FROM v_claim
GROUP BY 1 ORDER BY 1;

-- name: denials_by_reason
SELECT denial_reason AS reason, COUNT(*) AS denied_claims, ROUND(SUM(allowed_amount), 0) AS allowed_at_risk
FROM v_claim WHERE claim_status = 'Denied'
GROUP BY 1 ORDER BY denied_claims DESC;

-- name: cost_by_specialty
SELECT specialty, COUNT(*) AS claims, ROUND(SUM(paid_amount), 0) AS paid,
       ROUND(AVG(CASE WHEN claim_status = 'Paid' THEN paid_amount END), 0) AS avg_paid_per_claim
FROM v_claim GROUP BY 1 ORDER BY paid DESC;

-- name: network_cost
-- Out-of-network premium, compared within the same specialty so case mix doesn't distort it
SELECT specialty,
       ROUND(AVG(CASE WHEN network_status = 'In-network'     THEN allowed_amount END), 0) AS in_network_avg,
       ROUND(AVG(CASE WHEN network_status = 'Out-of-network' THEN allowed_amount END), 0) AS out_of_network_avg,
       ROUND(100.0 * (AVG(CASE WHEN network_status = 'Out-of-network' THEN allowed_amount END)
                    / AVG(CASE WHEN network_status = 'In-network'     THEN allowed_amount END) - 1), 0) AS premium_pct
FROM v_claim
WHERE claim_type IN ('Professional', 'Outpatient')
GROUP BY 1
HAVING out_of_network_avg IS NOT NULL
ORDER BY premium_pct DESC;

-- name: er_per_1000
-- ER visits per 1,000 members per year, by plan
WITH er AS (
    SELECT plan_type, COUNT(*) AS visits FROM v_claim
    WHERE specialty = 'Emergency Medicine' GROUP BY 1
), mm AS (
    SELECT m.plan_type, COUNT(*) AS member_months
    FROM fact_enrollment e JOIN dim_member m USING (member_id) GROUP BY 1
)
SELECT mm.plan_type, ROUND(1000.0 * 12 * er.visits / mm.member_months, 0) AS er_visits_per_1000
FROM mm JOIN er USING (plan_type) ORDER BY er_visits_per_1000 DESC;

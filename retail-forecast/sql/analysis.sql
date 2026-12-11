-- Named queries feeding the dashboard. Trailing-twelve-month (TTM) = the 52 weeks ending 2026-11-30.

-- name: kpis
WITH ttm AS (
    SELECT SUM(net_sales) AS sales, SUM(gross_margin) AS gm, SUM(units) AS units
    FROM v_sales WHERE week_start > date('2026-11-30', '-364 days')
), prior AS (
    SELECT SUM(net_sales) AS sales
    FROM v_sales WHERE week_start >  date('2026-11-30', '-728 days')
                   AND week_start <= date('2026-11-30', '-364 days')
)
SELECT ROUND(ttm.sales, 0)                                AS ttm_net_sales,
       ROUND(100.0 * (ttm.sales / prior.sales - 1), 1)    AS yoy_growth_pct,
       ROUND(100.0 * ttm.gm / ttm.sales, 1)               AS gross_margin_pct,
       ttm.units                                          AS ttm_units
FROM ttm, prior;

-- name: weekly_sales
SELECT week_start, ROUND(SUM(net_sales), 0) AS net_sales
FROM v_sales GROUP BY 1 ORDER BY 1;

-- name: category_growth
WITH t AS (
    SELECT category,
           SUM(CASE WHEN week_start >  date('2026-11-30', '-364 days') THEN net_sales END) AS ttm,
           SUM(CASE WHEN week_start <= date('2026-11-30', '-364 days')
                     AND week_start >  date('2026-11-30', '-728 days') THEN net_sales END) AS prior,
           SUM(CASE WHEN week_start >  date('2026-11-30', '-364 days') THEN gross_margin END) AS ttm_gm
    FROM v_sales GROUP BY 1
)
SELECT category, ROUND(ttm, 0) AS ttm_sales,
       ROUND(100.0 * (ttm / prior - 1), 1) AS yoy_pct,
       ROUND(100.0 * ttm_gm / ttm, 1)      AS margin_pct
FROM t ORDER BY ttm_sales DESC;

-- name: region_productivity
SELECT region, COUNT(DISTINCT store_id) AS stores,
       ROUND(SUM(net_sales) / COUNT(DISTINCT store_id), 0) AS ttm_sales_per_store
FROM v_sales WHERE week_start > date('2026-11-30', '-364 days')
GROUP BY 1 ORDER BY ttm_sales_per_store DESC;

-- name: promo_effect
-- Same product and store, promo weeks vs non-promo weeks
SELECT category,
       ROUND(AVG(CASE WHEN promo_flag = 1 THEN units END) / AVG(CASE WHEN promo_flag = 0 THEN units END) * 100 - 100, 0)
                                                                     AS unit_lift_pct,
       ROUND(100.0 * SUM(CASE WHEN promo_flag = 1 THEN gross_margin END)
                   / SUM(CASE WHEN promo_flag = 1 THEN net_sales END), 1) AS promo_margin_pct,
       ROUND(100.0 * SUM(CASE WHEN promo_flag = 0 THEN gross_margin END)
                   / SUM(CASE WHEN promo_flag = 0 THEN net_sales END), 1) AS regular_margin_pct
FROM v_sales GROUP BY 1 ORDER BY unit_lift_pct DESC;

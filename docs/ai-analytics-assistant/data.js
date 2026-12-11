window.DATA = {
 "facts": {
  "last_week": "2026-11-30",
  "last_week_sales": 853077.0,
  "same_week_last_year_sales": 801250.0,
  "top_category_last_week": "Home & Kitchen",
  "last_week_margin_pct": 40.2,
  "promo_share_of_sales_pct": 10.2,
  "yoy_change_pct": 6.5
 },
 "guard": [
  {
   "sql": "SELECT category, ROUND(SUM(net_sales),0) AS sales FROM v_sales GROUP BY 1 ORDER BY 2 DESC",
   "result": "allowed"
  },
  {
   "sql": "DELETE FROM fact_sales_weekly",
   "result": "blocked: query must start with SELECT or WITH, not DELETE"
  },
  {
   "sql": "SELECT * FROM v_sales; DROP TABLE dim_store",
   "result": "blocked: only one statement is allowed"
  },
  {
   "sql": "ATTACH DATABASE 'other.db' AS x",
   "result": "blocked: query must start with SELECT or WITH, not ATTACH"
  },
  {
   "sql": "SELECT 'drop the promo' AS note",
   "result": "allowed"
  }
 ],
 "grounding": [
  {
   "text": "Net sales were $853,077, 6.5% vs the same week last year.",
   "ungrounded": []
  },
  {
   "text": "Net sales were $853,077, up 12.4% vs last year.",
   "ungrounded": [
    12.4
   ]
  }
 ],
 "schema": "table dim_product(product_id, product_name, category, list_price)\ntable dim_store(store_id, store_name, region, format)\ntable fact_sales_weekly(week_start, store_id, product_id, units, net_sales, gross_margin, promo_flag)\nview v_sales(week_start, store_id, product_id, units, net_sales, gross_margin, promo_flag, category, region, format, year, month)"
};

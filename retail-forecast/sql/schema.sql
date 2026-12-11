-- Retail sales star schema (SQLite)

CREATE TABLE dim_product (
    product_id    TEXT PRIMARY KEY,
    product_name  TEXT NOT NULL,
    category      TEXT NOT NULL,
    list_price    REAL NOT NULL
);

CREATE TABLE dim_store (
    store_id    TEXT PRIMARY KEY,
    store_name  TEXT NOT NULL,
    region      TEXT NOT NULL,
    format      TEXT NOT NULL
);

-- grain: one row per store, product and week
CREATE TABLE fact_sales_weekly (
    week_start    TEXT NOT NULL,            -- Monday, YYYY-MM-DD
    store_id      TEXT NOT NULL REFERENCES dim_store(store_id),
    product_id    TEXT NOT NULL REFERENCES dim_product(product_id),
    units         INTEGER NOT NULL,
    net_sales     REAL NOT NULL,
    gross_margin  REAL NOT NULL,
    promo_flag    INTEGER NOT NULL,
    PRIMARY KEY (week_start, store_id, product_id)
);

CREATE VIEW v_sales AS
SELECT f.*, p.category, s.region, s.format,
       substr(f.week_start, 1, 4) AS year,
       substr(f.week_start, 1, 7) AS month
FROM fact_sales_weekly f
JOIN dim_product p USING (product_id)
JOIN dim_store   s USING (store_id);

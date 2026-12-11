-- Healthcare claims warehouse: star schema (SQLite; portable to SQL Server with minor type changes)

CREATE TABLE dim_member (
    member_id   TEXT PRIMARY KEY,
    plan_type   TEXT NOT NULL,      -- Medicaid | Medicare Advantage | Marketplace
    age_band    TEXT NOT NULL,
    gender      TEXT NOT NULL,
    state       TEXT NOT NULL
);

CREATE TABLE dim_provider (
    provider_id     TEXT PRIMARY KEY,
    specialty       TEXT NOT NULL,
    state           TEXT NOT NULL,
    network_status  TEXT NOT NULL    -- In-network | Out-of-network
);

-- one row per member per enrolled month: the denominator for PMPM and per-1,000 rates
CREATE TABLE fact_enrollment (
    member_id  TEXT NOT NULL REFERENCES dim_member(member_id),
    month      TEXT NOT NULL,        -- YYYY-MM
    PRIMARY KEY (member_id, month)
);

CREATE TABLE fact_claim (
    claim_id        TEXT PRIMARY KEY,
    member_id       TEXT NOT NULL REFERENCES dim_member(member_id),
    provider_id     TEXT NOT NULL REFERENCES dim_provider(provider_id),
    service_date    TEXT NOT NULL,
    paid_date       TEXT,
    claim_type      TEXT NOT NULL,   -- Professional | Outpatient | Inpatient | Pharmacy
    specialty       TEXT NOT NULL,
    claim_status    TEXT NOT NULL,   -- Paid | Denied | Pended
    denial_reason   TEXT,
    billed_amount   REAL NOT NULL,
    allowed_amount  REAL NOT NULL,
    paid_amount     REAL NOT NULL
);

CREATE INDEX ix_claim_service ON fact_claim(service_date);
CREATE INDEX ix_claim_member  ON fact_claim(member_id);
CREATE INDEX ix_claim_status  ON fact_claim(claim_status);

-- reporting view: claim enriched with month, plan and network
CREATE VIEW v_claim AS
SELECT c.*,
       substr(c.service_date, 1, 7)                       AS service_month,
       substr(c.service_date, 1, 4) || '-Q' ||
         ((CAST(substr(c.service_date, 6, 2) AS INTEGER) + 2) / 3) AS service_quarter,
       m.plan_type,
       p.network_status,
       CASE WHEN c.paid_date IS NOT NULL
            THEN julianday(c.paid_date) - julianday(c.service_date) END AS days_to_pay
FROM fact_claim c
JOIN dim_member   m ON m.member_id   = c.member_id
JOIN dim_provider p ON p.provider_id = c.provider_id;

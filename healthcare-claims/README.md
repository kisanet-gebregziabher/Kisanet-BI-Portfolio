# Health Plan Claims & Cost Dashboard

**Live dashboard:** https://kisanet-gebregziabher.github.io/Kisanet-BI-Portfolio/healthcare-claims/

**Question:** Where is the plan's money going, and which claim problems are costing it?

## Data model

Star schema (`sql/schema.sql`): `dim_member`, `dim_provider`, `fact_enrollment` (one row per member per month) and `fact_claim`, plus a reporting view `v_claim` that adds service month/quarter, plan, network status and days to pay.

The enrollment fact is the important design choice. Cost and utilization are divided by **member-months**, not member counts, so PMPM and per-1,000 rates stay correct while membership changes.

Synthetic data: 6,000 members, 72,900 member-months and ~94,000 claims across 2024–2025 (`generate_data.py`, seeded, no real patients).

## Measures (`sql/analysis.sql`)

| Measure | Definition |
|---|---|
| Paid PMPM | paid amount ÷ enrolled member-months, by plan and month |
| Denial rate | denied claims ÷ all claims, overall and for Imaging |
| Allowed $ at risk | allowed amount on denied claims, by reason |
| Out-of-network premium | avg allowed OON ÷ avg allowed in-network − 1, **within the same specialty** |
| ER visits per 1,000 | ER claims × 12 × 1,000 ÷ member-months |

## Findings

1. **Imaging denials went from 7.3% to 29.2% in 2025-Q2** and were still ~16% at year end. Missing prior authorization is the top denial reason ($1.3M allowed denied). That points to a provider-education and auth-workflow fix, not a coding problem.
2. **Out-of-network claims cost 34–39% more** than in-network claims for the same specialty.
3. **Inpatient is 1.5% of claims but 45% of paid dollars**, so it's where care management pays off most.
4. **Medicaid ER use is ~4× Marketplace** (672 vs 168 visits per 1,000 per year).

## Build

```bash
python healthcare-claims/generate_data.py
python common/build.py healthcare-claims
```

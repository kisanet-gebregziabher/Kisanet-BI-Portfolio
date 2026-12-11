# Retail Sales Performance & 13-Week Forecast

**Live dashboard:** https://kisanet-gebregziabher.github.io/Kisanet-BI-Portfolio/retail-forecast/

**Question:** How are we trending, which categories carry growth, do promotions pay, and what do the next 13 weeks look like?

## Data model

Star schema: `dim_product`, `dim_store` and `fact_sales_weekly` (grain: store × product × week; units, net sales, gross margin, promo flag), plus the view `v_sales`. Synthetic data: 18 stores, 42 products, 6 categories and 158 weeks through 2026-11-30, about 119,000 rows.

YoY uses **matched 52-week periods** (the last 364 days vs the 364 before), so week-day alignment and the holiday peak line up.

## Forecast (`extra_results.py`)

- Ridge regression on log weekly sales per category: linear trend plus 8 Fourier pairs for yearly seasonality.
- **Backtest first:** hold out the last 13 weeks and compare with a seasonal-naive baseline ("same week last year").
- Result: 3.3% average MAPE vs 6.7% for the baseline. The model wins in 5 of 6 categories. **Toys is the exception** (4.7% vs 4.3%), so for Toys the simpler baseline is the better call. The backtest window is Sep–Nov, so holiday-peak accuracy should be re-checked after this December.
- The final model is refit on all weeks to forecast Dec 2026 – Feb 2027 ($7.8M).

## Findings

1. **Home & Kitchen grows +18.2% YoY**, while Apparel shrinks (−6.2%).
2. **Promotions lift units 35–38% but cost ~15 points of gross margin rate.** In Electronics, promo margin falls to 9%.
3. **Northeast stores sell $1.9M each vs $1.4M in the Midwest**, a 38% gap per store.

## Build

```bash
python retail-forecast/generate_data.py
python common/build.py retail-forecast
```

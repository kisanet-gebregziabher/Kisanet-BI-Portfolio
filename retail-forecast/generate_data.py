"""Generate a synthetic multi-store retail dataset: weekly sales by store and product.

Synthetic data only. The layout is a standard retail star schema (product, store, weekly sales fact).

Patterns built in:
  * Strong Q4 holiday peak, smaller back-to-school bump in August.
  * Home & Kitchen grows ~18%/yr; Apparel declines ~6%/yr.
  * Promotions lift units ~35% but cut margin rate.
  * Northeast stores out-sell other regions per store.
"""
from pathlib import Path

import numpy as np
import pandas as pd

RNG = np.random.default_rng(11)
OUT = Path(__file__).parent / "data"
WEEKS = pd.date_range("2023-11-27", "2026-11-30", freq="W-MON")

CATEGORIES = {   # category: (base weekly units per product per store, avg price, margin rate, annual growth)
    "Apparel": (22, 34.0, 0.52, -0.06),
    "Home & Kitchen": (14, 48.0, 0.44, 0.18),
    "Beauty": (30, 19.0, 0.61, 0.07),
    "Electronics": (6, 129.0, 0.24, 0.02),
    "Grocery": (55, 6.5, 0.29, 0.03),
    "Toys": (10, 27.0, 0.41, 0.01),
}
REGIONS = {"Northeast": 1.25, "Southeast": 1.0, "Midwest": 0.9}


def products():
    rows = []
    i = 0
    for cat, (_, price, _, _) in CATEGORIES.items():
        for j in range(7):
            rows.append((f"SKU{i:03d}", f"{cat} item {j + 1}", cat, round(price * RNG.uniform(0.6, 1.5), 2)))
            i += 1
    return pd.DataFrame(rows, columns=["product_id", "product_name", "category", "list_price"])


def stores():
    rows = []
    for i in range(18):
        region = list(REGIONS)[i % 3]
        rows.append((f"ST{i:02d}", f"Store {i + 1:02d}", region,
                     RNG.choice(["Mall", "Street", "Outlet"], p=[.4, .4, .2])))
    return pd.DataFrame(rows, columns=["store_id", "store_name", "region", "format"])


def seasonality(weeks: pd.DatetimeIndex, cat: str) -> np.ndarray:
    woy = weeks.isocalendar().week.to_numpy().astype(float)
    holiday = np.exp(-((woy - 50.5) ** 2) / (2 * 2.2 ** 2)) * (1.4 if cat in ("Toys", "Electronics") else 0.8)
    bts = np.exp(-((woy - 33) ** 2) / (2 * 2.0 ** 2)) * (0.35 if cat in ("Apparel", "Electronics") else 0.05)
    summer = 0.08 * np.sin(2 * np.pi * (woy - 10) / 52)
    return 1 + holiday + bts + summer


def sales(prod, st):
    t_years = (WEEKS - WEEKS[0]).days.to_numpy() / 365.25
    frames = []
    promo_weeks = RNG.random((len(st), len(WEEKS))) < 0.12
    for cat, (base, _, margin, growth) in CATEGORIES.items():
        season = seasonality(WEEKS, cat)
        trend = (1 + growth) ** t_years
        for p in prod[prod.category == cat].itertuples():
            pop = RNG.uniform(0.6, 1.4)
            for si, s in enumerate(st.itertuples()):
                promo = promo_weeks[si] & (RNG.random(len(WEEKS)) < 0.5)
                lam = base * pop * REGIONS[s.region] * season * trend * np.where(promo, 1.35, 1.0)
                units = RNG.poisson(lam)
                price = p.list_price * np.where(promo, 0.8, 1.0)
                net = units * price
                gm = net * (margin - np.where(promo, 0.15, 0.0)) * RNG.normal(1, 0.02, len(WEEKS))
                frames.append(pd.DataFrame({
                    "week_start": WEEKS.strftime("%Y-%m-%d"), "store_id": s.store_id,
                    "product_id": p.product_id, "units": units, "net_sales": net.round(2),
                    "gross_margin": gm.round(2), "promo_flag": promo.astype(int),
                }))
    return pd.concat(frames, ignore_index=True)


def main():
    OUT.mkdir(exist_ok=True)
    prod, st = products(), stores()
    s = sales(prod, st)
    prod.to_csv(OUT / "products.csv", index=False)
    st.to_csv(OUT / "stores.csv", index=False)
    s.to_csv(OUT / "sales.csv", index=False)
    print(f"products={len(prod)} stores={len(st)} weeks={len(WEEKS)} rows={len(s):,} "
          f"net_sales=${s.net_sales.sum():,.0f}")


if __name__ == "__main__":
    main()

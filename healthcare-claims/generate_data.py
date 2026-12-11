"""Generate a synthetic health-plan claims dataset.

The data is synthetic (no real patients). Its structure follows public claims
layouts (member, provider, claim header, enrollment month), so the SQL and
dashboard work the same way they would on a real payer warehouse.

Patterns deliberately built in, so the analysis has something to find:
  * Prior-authorization denials for Imaging jump in 2025 Q2 after a policy change.
  * Out-of-network providers are paid ~35% more per claim than in-network.
  * ER visits per 1,000 are higher for Medicaid than for other plans.
"""
from pathlib import Path

import numpy as np
import pandas as pd

RNG = np.random.default_rng(42)
OUT = Path(__file__).parent / "data"
MONTHS = pd.period_range("2024-01", "2025-12", freq="M")

STATES = ["NY", "NJ", "MD", "VA", "PA"]
PLANS = {"Medicaid": 0.55, "Medicare Advantage": 0.20, "Marketplace": 0.25}
SPECIALTIES = {
    "Primary Care": 0.345, "Behavioral Health": 0.12, "Cardiology": 0.07,
    "Orthopedics": 0.07, "Imaging": 0.10, "Emergency Medicine": 0.015,
    "Hospital": 0.10, "Pharmacy": 0.18,
}
DENIAL_REASONS = [
    "Missing prior authorization", "Duplicate claim", "Eligibility",
    "Coding error", "Timely filing", "Not medically necessary",
]


def members(n=6000):
    plan = RNG.choice(list(PLANS), n, p=list(PLANS.values()))
    age = np.where(plan == "Medicare Advantage", RNG.integers(65, 90, n), RNG.integers(0, 64, n))
    bands = pd.cut(age, [-1, 17, 34, 49, 64, 120], labels=["0-17", "18-34", "35-49", "50-64", "65+"])
    start = RNG.integers(0, 18, n)                   # enrollment start month index
    length = RNG.integers(6, 25, n)                  # months enrolled
    return pd.DataFrame({
        "member_id": [f"M{i:05d}" for i in range(n)],
        "plan_type": plan,
        "age_band": bands.astype(str),
        "gender": RNG.choice(["F", "M"], n, p=[0.53, 0.47]),
        "state": RNG.choice(STATES, n, p=[0.4, 0.2, 0.15, 0.15, 0.1]),
        "start_idx": start,
        "end_idx": np.minimum(start + length, len(MONTHS)) - 1,
    })


def providers(n=450):
    spec = RNG.choice(list(SPECIALTIES), n, p=list(SPECIALTIES.values()))
    return pd.DataFrame({
        "provider_id": [f"P{i:04d}" for i in range(n)],
        "specialty": spec,
        "state": RNG.choice(STATES, n),
        "network_status": RNG.choice(["In-network", "Out-of-network"], n, p=[0.85, 0.15]),
    })


def enrollment(mem):
    rows = [(m, str(MONTHS[i])) for m, s, e in mem[["member_id", "start_idx", "end_idx"]].itertuples(index=False)
            for i in range(s, e + 1)]
    return pd.DataFrame(rows, columns=["member_id", "month"])


# (claim_type, mean allowed $, log-sd)
COST = {
    "Primary Care": ("Professional", 140, 0.5), "Behavioral Health": ("Professional", 160, 0.4),
    "Cardiology": ("Professional", 320, 0.6), "Orthopedics": ("Professional", 410, 0.7),
    "Imaging": ("Outpatient", 780, 0.6), "Emergency Medicine": ("Outpatient", 1450, 0.6),
    "Hospital": ("Inpatient", 14500, 0.7), "Pharmacy": ("Pharmacy", 95, 1.0),
}


def claims(mem, prov, enr):
    plan_of = mem.set_index("member_id")["plan_type"]
    # utilization: claims per member-month, by plan
    rate = enr["member_id"].map(plan_of).map({"Medicaid": 1.25, "Medicare Advantage": 1.9, "Marketplace": 0.9})
    n_claims = RNG.poisson(rate.to_numpy())
    idx = np.repeat(np.arange(len(enr)), n_claims)
    c = enr.iloc[idx].reset_index(drop=True)
    n = len(c)

    spec_p = np.array(list(SPECIALTIES.values()))
    spec = RNG.choice(list(SPECIALTIES), n, p=spec_p)
    # ER more common for Medicaid
    medicaid = c["member_id"].map(plan_of).eq("Medicaid").to_numpy()
    bump = medicaid & (RNG.random(n) < 0.03)
    spec[bump] = "Emergency Medicine"
    # inpatient rarer than its provider share suggests
    spec[(spec == "Hospital") & (RNG.random(n) < 0.85)] = "Primary Care"

    by_spec = {s: g["provider_id"].to_numpy() for s, g in prov.groupby("specialty")}
    provider = np.array([RNG.choice(by_spec[s]) for s in spec])
    oon = prov.set_index("provider_id").loc[provider, "network_status"].eq("Out-of-network").to_numpy()

    month = pd.PeriodIndex(c["month"], freq="M")
    day = RNG.integers(0, 28, n)
    service = month.to_timestamp() + pd.to_timedelta(day, "D")

    ctype = np.array([COST[s][0] for s in spec])
    mean = np.array([COST[s][1] for s in spec])
    sd = np.array([COST[s][2] for s in spec])
    allowed = mean * np.exp(RNG.normal(-sd**2 / 2, sd)) * np.where(oon, 1.35, 1.0)
    billed = allowed * RNG.uniform(1.6, 2.8, n)

    # denials
    p_deny = np.full(n, 0.07)
    p_deny[oon] += 0.04
    q2_2025 = (service >= "2025-04-01") & (service < "2025-07-01")
    after = service >= "2025-04-01"
    imaging = spec == "Imaging"
    p_deny[imaging & q2_2025] += 0.22          # policy change, then partial recovery
    p_deny[imaging & after & ~q2_2025] += 0.08
    denied = RNG.random(n) < p_deny
    reason = np.where(denied, RNG.choice(DENIAL_REASONS, n, p=[0.22, 0.2, 0.18, 0.18, 0.1, 0.12]), None)
    reason[denied & imaging & after] = np.where(
        RNG.random((denied & imaging & after).sum()) < 0.8, "Missing prior authorization",
        reason[denied & imaging & after])

    pended = ~denied & (RNG.random(n) < 0.02)
    status = np.where(denied, "Denied", np.where(pended, "Pended", "Paid"))
    member_share = np.where(c["member_id"].map(plan_of).eq("Medicaid"), 0.0, RNG.uniform(0.05, 0.2, n))
    paid = np.where(status == "Paid", allowed * (1 - member_share), 0.0)
    lag = np.clip(RNG.gamma(3.0, 6.0, n) + np.where(ctype == "Inpatient", 12, 0), 2, 120).astype(int)
    paid_date = np.where(status == "Paid", (service + pd.to_timedelta(lag, "D")).strftime("%Y-%m-%d"), None)

    return pd.DataFrame({
        "claim_id": [f"C{i:07d}" for i in range(n)],
        "member_id": c["member_id"],
        "provider_id": provider,
        "service_date": service.strftime("%Y-%m-%d"),
        "paid_date": paid_date,
        "claim_type": ctype,
        "specialty": spec,
        "claim_status": status,
        "denial_reason": reason,
        "billed_amount": billed.round(2),
        "allowed_amount": allowed.round(2),
        "paid_amount": paid.round(2),
    })


def main():
    OUT.mkdir(exist_ok=True)
    mem = members()
    prov = providers()
    enr = enrollment(mem)
    clm = claims(mem, prov, enr)
    mem.drop(columns=["start_idx", "end_idx"]).to_csv(OUT / "members.csv", index=False)
    prov.to_csv(OUT / "providers.csv", index=False)
    enr.to_csv(OUT / "enrollment.csv", index=False)
    clm.to_csv(OUT / "claims.csv", index=False)
    print(f"members={len(mem):,} member_months={len(enr):,} claims={len(clm):,}")


if __name__ == "__main__":
    main()

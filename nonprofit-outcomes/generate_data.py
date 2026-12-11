"""Generate a synthetic human-services nonprofit dataset (programs, participants, attendance, donors).

Synthetic data only: no real participants or donors. The structure mirrors a typical
case-management export plus a fundraising CRM export, joined in one reporting model.

Patterns built in for the analysis to find:
  * Attendance drives outcomes: participants attending >= 75% of sessions achieve their goal far more often.
  * Workforce Readiness loses many participants in the first 30 days.
  * Individual donor retention slips year over year while foundation giving holds.
"""
from pathlib import Path

import numpy as np
import pandas as pd

RNG = np.random.default_rng(7)
OUT = Path(__file__).parent / "data"
START, END = pd.Timestamp("2023-07-01"), pd.Timestamp("2026-06-30")   # FY2024 - FY2026

PROGRAMS = pd.DataFrame([
    ("PRG1", "Youth Mentoring", "Youth Development", "School engagement goal met", 0.30, 9),
    ("PRG2", "Foster Care Support", "Child Welfare", "Stable placement at 6 months", 0.20, 12),
    ("PRG3", "Workforce Readiness", "Economic Mobility", "Job placement within 90 days", 0.28, 4),
    ("PRG4", "Behavioral Health", "Health", "Treatment plan goals met", 0.22, 6),
], columns=["program_id", "program_name", "service_area", "target_outcome", "share", "months"])
ANNUAL_COST = {"PRG1": 610_000, "PRG2": 980_000, "PRG3": 540_000, "PRG4": 820_000}


def fiscal_year(d: pd.Series) -> pd.Series:
    return np.where(d.dt.month >= 7, d.dt.year + 1, d.dt.year)


def participants(n=2600):
    return pd.DataFrame({
        "participant_id": [f"PT{i:05d}" for i in range(n)],
        "age_group": RNG.choice(["Under 14", "14-17", "18-24", "25-44", "45+"], n, p=[.2, .22, .25, .23, .1]),
        "borough": RNG.choice(["Bronx", "Brooklyn", "Manhattan", "Queens", "Staten Island"], n,
                              p=[.32, .3, .14, .18, .06]),
        "referral_source": RNG.choice(["School", "Court/ACS", "Self", "Community partner", "Health provider"], n,
                                      p=[.25, .2, .2, .2, .15]),
    })


def enrollments(pt):
    n = len(pt)
    prog = RNG.choice(PROGRAMS["program_id"], n, p=PROGRAMS["share"])
    months = PROGRAMS.set_index("program_id").loc[prog, "months"].to_numpy()
    span = (END - START).days
    enroll = START + pd.to_timedelta(RNG.integers(0, span - 60, n), "D")
    # engagement: latent attendance propensity, better for school referrals
    base = RNG.beta(4, 2, n)
    base = np.clip(base + np.where(pt["referral_source"].eq("School"), 0.08, 0)
                   - np.where(pt["referral_source"].eq("Court/ACS"), 0.06, 0), 0.02, 0.99)
    # early dropout risk (first 30 days), highest in workforce
    early = RNG.random(n) < np.select([prog == "PRG3", prog == "PRG4"], [0.30, 0.14], 0.08)
    late = ~early & (RNG.random(n) < 0.12 + (0.6 - base) * 0.3)
    planned_exit = enroll + pd.to_timedelta(months * 30, "D")
    exit_date = np.where(early, enroll + pd.to_timedelta(RNG.integers(5, 30, n), "D"),
                np.where(late, enroll + pd.to_timedelta((months * 30 * RNG.uniform(.3, .8, n)).astype(int), "D"),
                         planned_exit))
    exit_date = pd.to_datetime(exit_date)
    status = np.where(early | late, "Dropped", "Completed")
    active = exit_date > END
    status[active] = "Active"
    # outcome depends on attendance
    attend_rate = np.where(early, base * 0.5, base)
    p_out = np.where(attend_rate >= 0.75, 0.72, np.where(attend_rate >= 0.5, 0.45, 0.18))
    outcome = np.where(status == "Completed", (RNG.random(n) < p_out).astype(int),
              np.where(status == "Dropped", (RNG.random(n) < 0.05).astype(int), None))
    return pd.DataFrame({
        "enrollment_id": [f"E{i:05d}" for i in range(n)],
        "participant_id": pt["participant_id"],
        "program_id": prog,
        "enroll_date": enroll.strftime("%Y-%m-%d"),
        "exit_date": np.where(active, None, exit_date.strftime("%Y-%m-%d")),
        "exit_status": status,
        "outcome_achieved": outcome,
    }), attend_rate


def sessions(enr, attend_rate):
    """Monthly attendance roll-up: scheduled vs attended sessions (4 per month)."""
    rows = []
    for (eid, s, e), r in zip(enr[["enrollment_id", "enroll_date", "exit_date"]].itertuples(index=False), attend_rate):
        end = pd.Timestamp(e) if isinstance(e, str) else END
        for m in pd.period_range(pd.Timestamp(s), end, freq="M"):
            rows.append((eid, str(m), 4, int(RNG.binomial(4, r))))
    return pd.DataFrame(rows, columns=["enrollment_id", "month", "sessions_scheduled", "sessions_attended"])


def costs():
    rows = []
    for fy in (2024, 2025, 2026):
        for pid, c in ANNUAL_COST.items():
            rows.append((pid, fy, round(c * (1 + 0.04 * (fy - 2024)) * RNG.uniform(.97, 1.03), 0)))
    return pd.DataFrame(rows, columns=["program_id", "fiscal_year", "cost"])


def donors_and_gifts(n=1800):
    dtype = RNG.choice(["Individual", "Foundation", "Corporate"], n, p=[.88, .05, .07])
    donors = pd.DataFrame({"donor_id": [f"D{i:05d}" for i in range(n)], "donor_type": dtype})
    gifts = []
    gid = 0
    for d, t in donors.itertuples(index=False):
        first_fy = RNG.choice([2024, 2025, 2026], p=[.5, .28, .22])
        retain = {"Individual": 0.52, "Foundation": 0.85, "Corporate": 0.65}[t]
        size = {"Individual": (5.0, 1.0), "Foundation": (10.3, 0.6), "Corporate": (8.6, 0.8)}[t]
        fy, active = first_fy, True
        while active and fy <= 2026:
            for _ in range(1 if t != "Individual" else RNG.integers(1, 3)):
                day = pd.Timestamp(f"{fy - 1}-07-01") + pd.Timedelta(days=int(RNG.integers(0, 365)))
                # year-end giving season
                if t == "Individual" and RNG.random() < 0.35:
                    day = pd.Timestamp(f"{fy - 1}-12-{RNG.integers(1, 32)}")
                gifts.append((f"G{gid:06d}", d, day.strftime("%Y-%m-%d"),
                              round(float(np.exp(RNG.normal(*size))), 2),
                              RNG.choice(["General", "PRG1", "PRG2", "PRG3", "PRG4"], p=[.6, .1, .1, .1, .1])))
                gid += 1
            fy += 1
            # individual retention erodes over time
            active = RNG.random() < (retain - (0.06 * (fy - 2025) if t == "Individual" else 0))
    g = pd.DataFrame(gifts, columns=["gift_id", "donor_id", "gift_date", "amount", "designation"])
    return donors, g


def main():
    OUT.mkdir(exist_ok=True)
    pt = participants()
    enr, rate = enrollments(pt)
    ses = sessions(enr, rate)
    donors, gifts = donors_and_gifts()
    PROGRAMS.drop(columns=["share", "months"]).to_csv(OUT / "programs.csv", index=False)
    pt.to_csv(OUT / "participants.csv", index=False)
    enr.to_csv(OUT / "enrollments.csv", index=False)
    ses.to_csv(OUT / "sessions.csv", index=False)
    costs().to_csv(OUT / "program_costs.csv", index=False)
    donors.to_csv(OUT / "donors.csv", index=False)
    gifts.to_csv(OUT / "gifts.csv", index=False)
    print(f"participants={len(pt):,} session_months={len(ses):,} donors={len(donors):,} gifts={len(gifts):,}")


if __name__ == "__main__":
    main()

# Program Outcomes & Fundraising

**Live dashboard:** https://kisanet-gebregziabher.github.io/Kisanet-BI-Portfolio/nonprofit-outcomes/

**Question:** Are participants finishing programs and reaching their goals, what does each successful outcome cost, and is the donor base holding?

## Data model

One reporting model joins two systems a human-services nonprofit typically has:

- **Case management:** `dim_program`, `dim_participant`, `fact_enrollment` (exit status, outcome), `fact_session` (monthly attendance roll-up), `fact_program_cost`
- **Fundraising CRM:** `dim_donor`, `fact_gift`

The views `v_enrollment` and `v_gift` handle the **July–June fiscal year** and attendance rate, so every query uses the same definitions.

Synthetic data for FY2024–FY2026: 2,600 participants, 4 programs, 1,800 donors (`generate_data.py`, seeded, no real people).

## Measures

| Measure | Definition |
|---|---|
| Completion rate | completed ÷ exited (active participants excluded) |
| Goal reached | outcome achieved ÷ completers (scorecard: ÷ all exits) |
| Early dropout | dropped within 30 days of enrollment ÷ exits |
| Cost per outcome | 3-year program cost ÷ participants who reached the goal |
| Donor retention | prior-year donors who gave again ÷ prior-year donors |

## Findings

1. **Attendance drives outcomes:** completers with 75%+ attendance reached their goal 66.4% of the time, compared with 24.9% under 50%. An attendance alert at week 4 gives staff time to step in.
2. **Workforce Readiness loses 31.8% of participants in the first 30 days**, about 3.8× Youth Mentoring. Intake and the first month are the place to fix.
3. **Cost per outcome runs from $6,846 (Youth Mentoring) to $17,714 (Foster Care Support).** These programs differ in intensity, so benchmark each one against peer programs, not against each other.
4. **Individual donor retention fell from 51.4% to 43.7%** while foundations gave 76% of FY2026 dollars. Revenue is growing but concentrating.

## Build

```bash
python nonprofit-outcomes/generate_data.py
python common/build.py nonprofit-outcomes
```

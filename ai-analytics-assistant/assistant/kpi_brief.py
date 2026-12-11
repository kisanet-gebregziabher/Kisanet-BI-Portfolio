"""Grounded executive brief: SQL computes the numbers, the model only writes the prose.

After the model writes, every number in its text is checked against the facts it was given.
A brief that mentions a number not in the facts is rejected instead of being sent.
"""
from __future__ import annotations

import json
import re
import sqlite3
from pathlib import Path

from .llm import LLM
from .text_to_sql import connect_readonly

BRIEF_SYSTEM = """You write a weekly retail performance brief for executives.
- 4-6 short bullet points, most important first.
- Use ONLY the numbers in the FACTS JSON, written exactly as given (you may add %, $ or commas).
- No forecasts, causes or recommendations that the facts don't support."""

FACT_SQL = {
    "last_week": "SELECT MAX(week_start) FROM v_sales",
    "last_week_sales": "SELECT ROUND(SUM(net_sales),0) FROM v_sales WHERE week_start=(SELECT MAX(week_start) FROM v_sales)",
    "same_week_last_year_sales": """SELECT ROUND(SUM(net_sales),0) FROM v_sales
        WHERE week_start=date((SELECT MAX(week_start) FROM v_sales),'-364 days')""",
    "top_category_last_week": """SELECT category FROM v_sales WHERE week_start=(SELECT MAX(week_start) FROM v_sales)
        GROUP BY category ORDER BY SUM(net_sales) DESC LIMIT 1""",
    "last_week_margin_pct": """SELECT ROUND(100.0*SUM(gross_margin)/SUM(net_sales),1) FROM v_sales
        WHERE week_start=(SELECT MAX(week_start) FROM v_sales)""",
    "promo_share_of_sales_pct": """SELECT ROUND(100.0*SUM(CASE WHEN promo_flag=1 THEN net_sales END)/SUM(net_sales),1)
        FROM v_sales WHERE week_start=(SELECT MAX(week_start) FROM v_sales)""",
}


def compute_facts(conn: sqlite3.Connection) -> dict:
    facts = {k: conn.execute(q).fetchone()[0] for k, q in FACT_SQL.items()}
    facts["yoy_change_pct"] = round(100 * (facts["last_week_sales"] / facts["same_week_last_year_sales"] - 1), 1)
    return facts


_NUM = re.compile(r"-?\d[\d,]*(?:\.\d+)?")


def numbers_in(text: str) -> set[float]:
    return {float(n.replace(",", "")) for n in _NUM.findall(text)}


def allowed_numbers(facts: dict) -> set[float]:
    nums: set[float] = set()
    for v in facts.values():
        if isinstance(v, (int, float)):
            nums |= {float(v), abs(float(v)), float(round(v)), abs(float(round(v)))}
        elif isinstance(v, str):
            nums |= numbers_in(v)
    return nums


def ungrounded_numbers(text: str, facts: dict) -> set[float]:
    """Numbers in text not present in facts. Small integers (list markers, '4 bullets') are ignored."""
    allowed = allowed_numbers(facts)
    return {n for n in numbers_in(text) if n not in allowed and not (n.is_integer() and 0 <= n <= 10)}


class UngroundedBrief(ValueError):
    pass


def write_brief(db_path: str | Path, llm: LLM) -> tuple[str, dict]:
    conn = connect_readonly(db_path)
    try:
        facts = compute_facts(conn)
    finally:
        conn.close()
    text = llm.complete(BRIEF_SYSTEM, "FACTS:\n" + json.dumps(facts, indent=2)).strip()
    bad = ungrounded_numbers(text, facts)
    if bad:
        raise UngroundedBrief(f"brief contains numbers not in the facts: {sorted(bad)}")
    return text, facts

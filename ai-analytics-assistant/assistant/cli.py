"""Command line entry point.

    python -m assistant.cli ask "Which category grew fastest this year?" --db retail
    python -m assistant.cli brief --db retail
"""
from __future__ import annotations

import argparse
from pathlib import Path

from .kpi_brief import write_brief
from .llm import default_llm
from .text_to_sql import ask, format_rows

ROOT = Path(__file__).resolve().parents[2]
DBS = {
    "retail": ROOT / "retail-forecast" / "data" / "retail_forecast.db",
    "healthcare": ROOT / "healthcare-claims" / "data" / "healthcare_claims.db",
    "nonprofit": ROOT / "nonprofit-outcomes" / "data" / "nonprofit_outcomes.db",
}


def main() -> None:
    p = argparse.ArgumentParser(description="AI analytics assistant")
    sub = p.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("ask")
    a.add_argument("question")
    a.add_argument("--db", choices=DBS, default="retail")
    b = sub.add_parser("brief")
    b.add_argument("--db", choices=["retail"], default="retail")
    args = p.parse_args()

    llm = default_llm()
    if args.cmd == "ask":
        ans = ask(args.question, DBS[args.db], llm)
        print(f"SQL:\n{ans.sql}\n\n{format_rows(ans.columns, ans.rows, 20)}\n\n{ans.summary}")
    else:
        text, _ = write_brief(DBS[args.db], llm)
        print(text)


if __name__ == "__main__":
    main()

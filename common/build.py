"""Build one project: load its CSVs into SQLite, run its named queries, export dashboard data.

Usage:  python common/build.py healthcare-claims
"""
from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
from sqlutil import load_named_queries, run_queries, write_dashboard_data  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent

# csv file -> table name, per project
TABLES = {
    "healthcare-claims": {
        "members.csv": "dim_member", "providers.csv": "dim_provider",
        "enrollment.csv": "fact_enrollment", "claims.csv": "fact_claim",
    },
    "nonprofit-outcomes": {
        "programs.csv": "dim_program", "participants.csv": "dim_participant",
        "enrollments.csv": "fact_enrollment", "sessions.csv": "fact_session",
        "program_costs.csv": "fact_program_cost", "donors.csv": "dim_donor", "gifts.csv": "fact_gift",
    },
    "retail-forecast": {
        "products.csv": "dim_product", "stores.csv": "dim_store",
        "sales.csv": "fact_sales_weekly",
    },
}


def build(project: str) -> Path:
    pdir = ROOT / project
    db_path = pdir / "data" / f"{project.replace('-', '_')}.db"
    db_path.unlink(missing_ok=True)
    conn = sqlite3.connect(db_path)
    conn.executescript((pdir / "sql" / "schema.sql").read_text())
    for csv, table in TABLES[project].items():
        df = pd.read_csv(pdir / "data" / csv)
        df.to_sql(table, conn, if_exists="append", index=False)
    conn.commit()
    results = run_queries(conn, load_named_queries(pdir / "sql" / "analysis.sql"))
    extra = pdir / "extra_results.py"          # optional python step (e.g. forecasting)
    if extra.exists():
        ns: dict = {}
        exec(compile(extra.read_text(), str(extra), "exec"), ns)
        results.update(ns["extra"](conn))
    conn.close()
    write_dashboard_data(results, ROOT / "docs" / project / "data.js")
    return db_path


if __name__ == "__main__":
    for p in sys.argv[1:]:
        print("built", build(p))

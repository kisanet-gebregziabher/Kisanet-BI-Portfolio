"""Small helpers shared by the portfolio projects.

- load named SQL blocks from a .sql file ("-- name: query_name" headers)
- run them against SQLite and return plain Python rows
- write dashboard data as a JS file the static dashboards can load
"""
from __future__ import annotations

import json
import re
import sqlite3
from pathlib import Path

_NAME = re.compile(r"^--\s*name:\s*(\w+)\s*$", re.MULTILINE)


def load_named_queries(path: str | Path) -> dict[str, str]:
    text = Path(path).read_text()
    parts = _NAME.split(text)
    # parts = [preamble, name1, body1, name2, body2, ...]
    return {parts[i]: parts[i + 1].strip().rstrip(";") for i in range(1, len(parts), 2)}


def run_queries(conn: sqlite3.Connection, queries: dict[str, str]) -> dict[str, list[dict]]:
    out = {}
    for name, sql in queries.items():
        cur = conn.execute(sql)
        cols = [c[0] for c in cur.description]
        out[name] = [dict(zip(cols, row)) for row in cur.fetchall()]
    return out


def write_dashboard_data(results: dict, path: str | Path) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(results, indent=1, default=float)
    path.write_text(f"window.DATA = {payload};\n")

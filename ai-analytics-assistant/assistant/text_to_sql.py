"""Ask questions of a SQLite warehouse in plain English.

Flow: introspect schema -> model writes SQL -> guard checks it -> run read-only with limits
-> on a database error, the model gets one chance to fix its query -> model explains the result
using only the returned rows.
"""
from __future__ import annotations

import sqlite3
import time
from dataclasses import dataclass, field
from pathlib import Path

from .llm import LLM
from .sql_guard import UnsafeSQL, check, extract_sql

MAX_ROWS = 200
TIME_LIMIT_S = 5.0

SQL_SYSTEM = """You write SQLite queries for a business-intelligence analyst.
Rules:
- Return ONE read-only query (SELECT or WITH) inside a ```sql block, nothing else.
- Use only the tables, views and columns in the schema provided.
- Prefer the reporting views (names starting with v_) when they fit.
- Round money to 0 decimals and percentages to 1 decimal.
- If the question can't be answered from the schema, return: ```sql
SELECT 'not answerable from this data' AS note
```"""

ANSWER_SYSTEM = """You explain query results to a business stakeholder in 2-4 plain sentences.
Use only numbers that appear in the result rows. Do not speculate about causes the data doesn't show.
If the result is empty, say so."""


@dataclass
class Answer:
    question: str
    sql: str
    columns: list[str]
    rows: list[tuple]
    summary: str
    attempts: int
    notes: list[str] = field(default_factory=list)


class _ROConnection(sqlite3.Connection):
    """SQLite connection that carries a per-query deadline (checked by a progress handler)."""
    deadline: dict


def connect_readonly(db_path: str | Path) -> sqlite3.Connection:
    uri = f"file:{Path(db_path).resolve()}?mode=ro"
    conn = sqlite3.connect(uri, uri=True, factory=_ROConnection)
    conn.deadline = {"t": float("inf")}
    conn.set_progress_handler(lambda: 1 if time.monotonic() > conn.deadline["t"] else 0, 10_000)
    return conn


def schema_text(conn: sqlite3.Connection) -> str:
    out = []
    for name, kind, sql in conn.execute(
            "SELECT name, type, sql FROM sqlite_master WHERE type IN ('table','view') ORDER BY type, name"):
        cols = [r[1] for r in conn.execute(f'PRAGMA table_info("{name}")')]
        out.append(f"{kind} {name}({', '.join(cols)})")
    return "\n".join(out)


def run_query(conn: sqlite3.Connection, sql: str) -> tuple[list[str], list[tuple]]:
    conn.deadline["t"] = time.monotonic() + TIME_LIMIT_S
    cur = conn.execute(sql)
    cols = [c[0] for c in cur.description]
    return cols, cur.fetchmany(MAX_ROWS)


def format_rows(cols: list[str], rows: list[tuple], limit: int = 50) -> str:
    lines = [" | ".join(cols)] + [" | ".join(str(v) for v in r) for r in rows[:limit]]
    if len(rows) > limit:
        lines.append(f"... {len(rows) - limit} more rows")
    return "\n".join(lines)


def ask(question: str, db_path: str | Path, llm: LLM) -> Answer:
    conn = connect_readonly(db_path)
    try:
        schema = schema_text(conn)
        prompt = f"Schema:\n{schema}\n\nQuestion: {question}"
        notes: list[str] = []
        sql = ""
        for attempt in (1, 2):
            sql = check(extract_sql(llm.complete(SQL_SYSTEM, prompt)))   # UnsafeSQL is never retried
            try:
                cols, rows = run_query(conn, sql)
                break
            except sqlite3.Error as e:
                notes.append(f"attempt {attempt} failed: {e}")
                if attempt == 2:
                    raise
                prompt += f"\n\nYour previous query:\n{sql}\nfailed with: {e}\nFix it."
        summary = llm.complete(ANSWER_SYSTEM,
                               f"Question: {question}\n\nSQL:\n{sql}\n\nResult:\n{format_rows(cols, rows)}")
        return Answer(question, sql, cols, rows, summary.strip(), attempt, notes)
    finally:
        conn.close()


__all__ = ["ask", "Answer", "UnsafeSQL", "connect_readonly", "schema_text"]

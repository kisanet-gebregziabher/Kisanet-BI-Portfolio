"""Read-only guard for model-written SQL.

An LLM must never be able to change data. This module is one of three layers:
  1. this static check (single SELECT/WITH statement, no write or admin keywords),
  2. the database is opened read-only (SQLite URI mode=ro),
  3. execution has a row cap and a time limit.
"""
from __future__ import annotations

import re

FORBIDDEN = {
    "insert", "update", "delete", "drop", "alter", "create", "replace", "truncate",
    "attach", "detach", "pragma", "vacuum", "reindex", "grant", "revoke", "merge", "exec", "execute",
}


class UnsafeSQL(ValueError):
    pass


def _strip_comments_and_strings(sql: str) -> str:
    sql = re.sub(r"--[^\n]*", " ", sql)
    sql = re.sub(r"/\*.*?\*/", " ", sql, flags=re.S)
    sql = re.sub(r"'(?:[^']|'')*'", "''", sql)       # string literals can't hide keywords
    sql = re.sub(r'"(?:[^"]|"")*"', '""', sql)
    return sql


def extract_sql(text: str) -> str:
    """Pull SQL out of a model reply that may wrap it in a ```sql fence."""
    m = re.search(r"```(?:sql)?\s*(.*?)```", text, flags=re.S | re.I)
    return (m.group(1) if m else text).strip()


def check(sql: str) -> str:
    """Return the cleaned statement if it is a single read-only query, else raise UnsafeSQL."""
    stmt = sql.strip().rstrip(";").strip()
    if not stmt:
        raise UnsafeSQL("empty query")
    bare = _strip_comments_and_strings(stmt)
    if ";" in bare:
        raise UnsafeSQL("only one statement is allowed")
    first = bare.strip().split(None, 1)[0].lower()
    if first not in ("select", "with"):
        raise UnsafeSQL(f"query must start with SELECT or WITH, not {first.upper()}")
    words = set(re.findall(r"[a-z_]+", bare.lower()))
    bad = sorted(words & FORBIDDEN)
    if bad:
        raise UnsafeSQL(f"forbidden keyword(s): {', '.join(bad)}")
    return stmt

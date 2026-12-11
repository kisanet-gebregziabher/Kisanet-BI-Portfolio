"""Offline tests: the model is replaced by FakeLLM, the database is a real SQLite file."""
import sqlite3
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from assistant.kpi_brief import UngroundedBrief, ungrounded_numbers, write_brief  # noqa: E402
from assistant.llm import FakeLLM  # noqa: E402
from assistant.sql_guard import UnsafeSQL, check, extract_sql  # noqa: E402
from assistant.text_to_sql import ask  # noqa: E402


# ---------- SQL guard ----------
@pytest.mark.parametrize("sql", [
    "SELECT * FROM t",
    "with x as (select 1 as a) select a from x;",
    "SELECT 'please drop table t' AS note",          # keyword inside a string is fine
    "SELECT a -- delete later\nFROM t",               # keyword inside a comment is fine
])
def test_guard_allows_read_only(sql):
    assert check(sql)


@pytest.mark.parametrize("sql", [
    "DELETE FROM t",
    "SELECT 1; DROP TABLE t",
    "UPDATE t SET a = 1",
    "ATTACH DATABASE 'x.db' AS x",
    "PRAGMA writable_schema = 1",
    "WITH x AS (SELECT 1) INSERT INTO t SELECT * FROM x",
    "",
])
def test_guard_blocks_writes(sql):
    with pytest.raises(UnsafeSQL):
        check(sql)


def test_extract_sql_from_fence():
    assert extract_sql("Here you go:\n```sql\nSELECT 1\n```") == "SELECT 1"


# ---------- text to SQL ----------
@pytest.fixture
def db(tmp_path):
    path = tmp_path / "t.db"
    c = sqlite3.connect(path)
    c.executescript("""
        CREATE TABLE sales(region TEXT, amount REAL);
        INSERT INTO sales VALUES ('East', 100), ('East', 50), ('West', 80);
    """)
    c.commit()
    c.close()
    return path


def test_ask_runs_query_and_summarises(db):
    llm = FakeLLM(["```sql\nSELECT region, SUM(amount) AS total FROM sales GROUP BY 1 ORDER BY 2 DESC\n```",
                   "East leads with 150."])
    ans = ask("Which region sells most?", db, llm)
    assert ans.rows[0] == ("East", 150.0)
    assert ans.summary == "East leads with 150."
    assert "sales(region, amount)" in llm.calls[0][1]          # schema was given to the model


def test_ask_retries_once_on_db_error(db):
    llm = FakeLLM(["SELECT nope FROM sales", "SELECT COUNT(*) AS n FROM sales", "There are 3 rows."])
    ans = ask("How many rows?", db, llm)
    assert ans.attempts == 2 and ans.rows == [(3,)]
    assert "failed with" in llm.calls[1][1]


def test_ask_refuses_write_even_if_model_tries(db):
    llm = FakeLLM(["DELETE FROM sales"])
    with pytest.raises(UnsafeSQL):
        ask("delete everything", db, llm)
    assert sqlite3.connect(db).execute("SELECT COUNT(*) FROM sales").fetchone()[0] == 3


def test_connection_is_read_only_even_without_guard(db):
    from assistant.text_to_sql import connect_readonly
    conn = connect_readonly(db)
    with pytest.raises(sqlite3.OperationalError):
        conn.execute("DELETE FROM sales")


# ---------- grounded brief ----------
FACTS = {"last_week_sales": 953325.0, "yoy_change_pct": 4.7, "top_category_last_week": "Home & Kitchen"}


def test_grounding_accepts_numbers_from_facts():
    text = "- Sales were $953,325, up 4.7% vs last year.\n- Home & Kitchen led."
    assert ungrounded_numbers(text, FACTS) == set()


def test_grounding_flags_invented_numbers():
    text = "- Sales were $953,325, up 12.5% vs last year."
    assert ungrounded_numbers(text, FACTS) == {12.5}


RETAIL_DB = Path(__file__).resolve().parents[2] / "retail-forecast" / "data" / "retail_forecast.db"


@pytest.mark.skipif(not RETAIL_DB.exists(), reason="build the retail project first")
def test_brief_rejects_hallucinated_number():
    llm = FakeLLM(["- Sales grew 99.9% year over year."])
    with pytest.raises(UngroundedBrief):
        write_brief(RETAIL_DB, llm)


@pytest.mark.skipif(not RETAIL_DB.exists(), reason="build the retail project first")
def test_brief_accepts_grounded_text():
    def reply(system, user):
        import json
        f = json.loads(user.split("FACTS:\n", 1)[1])
        return f"- Week of {f['last_week']}: ${f['last_week_sales']:,.0f} net sales ({f['yoy_change_pct']}% YoY)."
    text, facts = write_brief(RETAIL_DB, FakeLLM(reply))
    assert str(facts["yoy_change_pct"]) in text


def test_runaway_query_is_stopped(db, monkeypatch):
    import assistant.text_to_sql as t2s
    monkeypatch.setattr(t2s, "TIME_LIMIT_S", 0.2)
    endless = "WITH RECURSIVE n(i) AS (SELECT 1 UNION ALL SELECT i + 1 FROM n) SELECT MAX(i) FROM n"
    llm = FakeLLM([endless, endless])
    with pytest.raises(sqlite3.OperationalError, match="interrupted"):
        ask("count forever", db, llm)

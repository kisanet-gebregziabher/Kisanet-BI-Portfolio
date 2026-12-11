# AI Analytics Assistant

**Project page:** https://kisanet-gebregziabher.github.io/Kisanet-BI-Portfolio/ai-analytics-assistant/

Business users ask a question in plain English and get an answer from the warehouse. An LLM (Claude or OpenAI) writes the SQL, but it **cannot change data** and **cannot put invented numbers in front of executives**.

## Two features

**`ask`: text-to-SQL** (`assistant/text_to_sql.py`)
1. Read the schema from the database.
2. The model writes one query.
3. `sql_guard.check()` allows only a single `SELECT`/`WITH` statement and blocks write and admin keywords (ignoring keywords inside strings and comments).
4. Run it on a **read-only connection** (`mode=ro`) with a 5-second time limit and a 200-row cap.
5. If the database rejects the query, the model sees the error and gets one retry. A guard rejection is never retried.
6. The model explains the result using only the returned rows.

**`brief`: grounded executive brief** (`assistant/kpi_brief.py`)
SQL computes the facts (last week's sales, YoY, top category, margin, promo share). The model writes the bullets. Then every number in the text is checked against the facts, and a brief with a number that isn't in the data raises `UngroundedBrief` instead of being sent.

## Usage

```bash
pip install -r ../requirements.txt anthropic     # or: openai
python ../common/build.py retail-forecast healthcare-claims nonprofit-outcomes
export ANTHROPIC_API_KEY=...                      # or OPENAI_API_KEY; LLM_MODEL to override the model
python -m assistant.cli ask "Which category grew fastest in the last 52 weeks?" --db retail
python -m assistant.cli ask "Denial rate for imaging claims by quarter?" --db healthcare
python -m assistant.cli brief --db retail
```

## Tests

`python -m pytest -q tests` runs 21 tests offline with a fake model: guard allow and block cases, a read-only connection that refuses writes even without the guard, retry on bad SQL, a runaway recursive query stopped by the time limit, and grounding accept and reject on the real retail database.

`make_demo_data.py` produces the guard and grounding examples shown on the project page from the real code. It shows no model output.

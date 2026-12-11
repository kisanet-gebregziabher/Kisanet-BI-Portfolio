"""Produce the real (not mocked) outputs shown on the project page: KPI facts from the retail DB,
guard decisions on sample queries, and the schema the model sees. No model output is shown here."""
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from assistant.kpi_brief import compute_facts, ungrounded_numbers
from assistant.sql_guard import UnsafeSQL, check
from assistant.text_to_sql import connect_readonly, schema_text

ROOT = Path(__file__).resolve().parent.parent
db = ROOT / "retail-forecast" / "data" / "retail_forecast.db"
conn = connect_readonly(db)
facts = compute_facts(conn)
schema = schema_text(conn)
conn.close()

samples = [
    "SELECT category, ROUND(SUM(net_sales),0) AS sales FROM v_sales GROUP BY 1 ORDER BY 2 DESC",
    "DELETE FROM fact_sales_weekly",
    "SELECT * FROM v_sales; DROP TABLE dim_store",
    "ATTACH DATABASE 'other.db' AS x",
    "SELECT 'drop the promo' AS note",
]
guard = []
for s in samples:
    try:
        check(s); guard.append({"sql": s, "result": "allowed"})
    except UnsafeSQL as e:
        guard.append({"sql": s, "result": f"blocked: {e}"})

draft_ok = f"Net sales were ${facts['last_week_sales']:,.0f}, {facts['yoy_change_pct']}% vs the same week last year."
draft_bad = f"Net sales were ${facts['last_week_sales']:,.0f}, up 12.4% vs last year."
grounding = [
    {"text": draft_ok, "ungrounded": sorted(ungrounded_numbers(draft_ok, facts))},
    {"text": draft_bad, "ungrounded": sorted(ungrounded_numbers(draft_bad, facts))},
]
out = ROOT / "docs" / "ai-analytics-assistant" / "data.js"
out.parent.mkdir(parents=True, exist_ok=True)
out.write_text("window.DATA = " + json.dumps({"facts": facts, "guard": guard, "grounding": grounding,
                                              "schema": schema}, indent=1) + ";\n")
print(json.dumps({"facts": facts, "guard": guard, "grounding": grounding}, indent=1))

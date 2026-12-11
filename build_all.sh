#!/usr/bin/env bash
# Generate all synthetic data, build the SQLite databases, refresh dashboard data and run tests.
set -euo pipefail
cd "$(dirname "$0")"
for p in healthcare-claims nonprofit-outcomes retail-forecast; do
  python3 "$p/generate_data.py"
done
python3 common/build.py healthcare-claims nonprofit-outcomes retail-forecast
python3 ai-analytics-assistant/make_demo_data.py > /dev/null
python3 -m pytest -q ai-analytics-assistant/tests

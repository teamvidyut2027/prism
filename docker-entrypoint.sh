#!/bin/sh
# "serve" (default): build the benchmark if it is missing, then start the dashboard.
# Anything else is executed as given, e.g. `python -m prism reproduce` or `python -m pytest -q`.
set -e
if [ "$1" = "serve" ]; then
  if [ ! -f data/datasets/prism-core/dataset.json ]; then
    echo "[prism] first start: building prism-core (about 1 minute)..."
    python -m prism build --name prism-core --per-cell 8
  fi
  # committed benchmark runs (Opus 5.5, Haiku 5.5, pixel oracle, blind baselines); existing runs are kept
  python -m prism runs import data/seed/runs.json.gz
  exec python -m prism serve --host "${PRISM_HOST:-0.0.0.0}" --port "${PORT:-${PRISM_PORT:-8000}}"
fi
exec "$@"

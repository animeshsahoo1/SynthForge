"""Benchmark: how fast does SynthForge write N rows? (problem setter: 100k+ rows in < 30 s)

Usage:  PYTHONPATH=code/src python scripts/bench.py [rows] [formats...]
        PYTHONPATH=code/src python scripts/bench.py 100000 csv
        SYNTHFORGE_WORKERS=4 PYTHONPATH=code/src python scripts/bench.py 100000 csv   (parallel generation)

Measures the full runner (generate -> inject -> write -> manifest) with whatever stage
functions are wired in runner.Stages (stand-ins until the real modules land).
"""

from __future__ import annotations

import os
import platform
import sys
import tempfile
import time
from pathlib import Path

from synthforge.runner import run

SCHEMA = {
    "schema_id": "bench", "schema_version": "1.0.0",
    "entities": [{"name": "transactions", "fields": [
        {"name": "txn_id", "type": "uuid"},
        {"name": "account_id", "type": "integer", "min": 1, "max": 50000},
        {"name": "amount", "type": "decimal", "scale": 2, "min": 1, "max": 5000},
        {"name": "currency", "type": "category", "enum": ["USD", "EUR", "GBP", "JPY"]},
        {"name": "booked_at", "type": "timestamp"},
        {"name": "value_date", "type": "date"},
        {"name": "is_reversal", "type": "boolean"},
        {"name": "email", "type": "email"},
        {"name": "memo", "type": "string"},
        {"name": "location", "type": "object", "fields": [{"name": "city", "type": "string"}]},
    ]}],
    "relationships": [],
}


def main() -> None:
    rows = int(sys.argv[1]) if len(sys.argv) > 1 else 100_000
    formats = sys.argv[2:] or ["csv"]
    config = {"config_id": "bench", "seed": 1, "volume": {"transactions": rows}, "outputs": {"formats": formats},
              "runner": {"workers": int(os.environ.get("SYNTHFORGE_WORKERS", "1"))}}
    with tempfile.TemporaryDirectory() as tmp:
        start = time.perf_counter()
        result = run(SCHEMA, config, Path(tmp) / "pack")
        seconds = time.perf_counter() - start
        size = sum(f["bytes"] for f in result.files)
    print(f"rows={rows} formats={','.join(formats)} seconds={seconds:.2f} "
          f"rows_per_s={rows * len(formats) / seconds:,.0f} bytes={size:,} "
          f"workers={config['runner']['workers']} python={platform.python_version()} machine={platform.machine()}")


if __name__ == "__main__":
    main()

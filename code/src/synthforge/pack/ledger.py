"""Writes the anomaly ledger CSV with the organisers' columns (rows come from module 2)."""

from __future__ import annotations

import csv
from pathlib import Path
from typing import Any, Iterable, Mapping

from synthforge.writers.base import FileInfo, HashingSink
from synthforge.writers.render import scalar_text

LEDGER_COLUMNS = ["ledger_id", "pack_id", "config_rule_id", "case_class", "defect_id", "entity",
                  "record_ref", "record_position", "field", "original_value", "injected_value",
                  "expected_check", "notes"]


def write_ledger(path: Path, rows: Iterable[Mapping[str, Any]], pack_id: str = "") -> FileInfo:
    """One line per altered record. Missing ledger_id/pack_id are filled (L0001, ...)."""
    records = 0
    with HashingSink(Path(path)) as sink:
        w = csv.writer(sink, lineterminator="\n")
        w.writerow(LEDGER_COLUMNS)
        for row in rows:
            records += 1
            filled = dict(row)
            filled.setdefault("ledger_id", f"L{records:04d}")
            filled.setdefault("pack_id", pack_id)
            w.writerow([scalar_text(filled.get(c)) for c in LEDGER_COLUMNS])
        digest = sink.close()
    return FileInfo(path=str(path), format="csv", entity=None, records=records,
                    bytes=sink.bytes, sha256=digest)

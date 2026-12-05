import csv
from pathlib import Path

from .entry import COLUMNS, LedgerEntry


def write_ledger(path, entries) -> None:
    """Write anomaly_ledger.csv (header even when empty; LF; UTF-8)."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=COLUMNS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(e.as_record() for e in entries)


def read_ledger(path) -> list:
    with open(path, encoding="utf-8", newline="") as handle:
        return [LedgerEntry(**rec) for rec in csv.DictReader(handle)]

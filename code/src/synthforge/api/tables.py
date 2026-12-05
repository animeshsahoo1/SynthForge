"""Rows and ledger entries -> the tables the UI shows (cells as text, flagged cells with their ledger entry)."""

from __future__ import annotations

import datetime as dt
from decimal import Decimal
from typing import Any, Iterable, Mapping

from .scenario import catalog

CLASSES = ("bad", "anomaly", "boundary_valid")


def text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (dt.datetime, dt.date)):
        return value.isoformat()
    if isinstance(value, Decimal):
        return format(value, "f")
    if isinstance(value, (list, tuple)):
        return "|".join(text(v) for v in value)
    return str(value)


def flat(row: Mapping, prefix: str = "") -> dict[str, str]:
    """Nested objects become dotted columns, arrays one ``|`` separated cell. Meta keys (``_x``) are left out."""
    out: dict[str, str] = {}
    for key, value in row.items():
        if key.startswith("_") and not prefix:
            continue
        if isinstance(value, Mapping):
            out.update(flat(value, f"{prefix}{key}."))
        else:
            out[f"{prefix}{key}"] = text(value)
    return out


def _defect(defect_id: str) -> dict:
    return next((d for d in catalog()["defects"] if d["defect_id"] == defect_id), {})


def case_class(entry: Mapping) -> str:
    c = entry.get("case_class")
    return c if c in CLASSES else "bad"


def explanation(entry: Mapping) -> str:
    d = _defect(entry.get("defect_id", ""))
    return " ".join(x for x in (d.get("expected_outcome") or d.get("description"), entry.get("notes")) if x)


def cell_flag(entry: Mapping) -> dict:
    d = _defect(entry.get("defect_id", ""))
    return {"ledgerId": entry["ledger_id"], "class": case_class(entry), "defectId": entry["defect_id"],
            "defectName": d.get("name", entry["defect_id"]), "field": entry.get("field", ""),
            "original": entry.get("original_value", ""), "injected": entry.get("injected_value", ""),
            "expectedCheck": entry.get("expected_check", ""), "explanation": explanation(entry)}


def finding(entry: Mapping) -> dict:
    d = _defect(entry.get("defect_id", ""))
    return {"ledgerId": entry["ledger_id"], "class": case_class(entry), "defectId": entry["defect_id"],
            "defectName": d.get("name", entry["defect_id"]), "entity": entry.get("entity", ""),
            "ref": entry.get("record_ref") or entry.get("field", ""), "explanation": explanation(entry)}


def counts(ledger: Iterable[Mapping]) -> dict[str, int]:
    out = {c: 0 for c in CLASSES}
    for entry in ledger:
        out[case_class(entry)] += 1
    return out


def build_table(entity: str, rows: list[Mapping], ledger: list[Mapping], pk: list[str], *, only_flagged: bool = False,
                first: int = 100, flagged_cap: int = 300, extra: list[Mapping] | None = None):
    """The UI table of one entity and the ledger entries that point at no row of it.

    ``rows`` are raw rows (or already flat) in output order. A ledger entry points at a row by record_position (1-based),
    else by record_ref equal to the row's key.
    """
    cells = [flat(r) for r in rows]
    if extra:
        cells = [{**e, **c} for e, c in zip(extra, cells)]
    columns = list(dict.fromkeys(k for c in cells for k in c))
    keys = [("|".join(c.get(k, "") for k in pk) if pk and all(k in c for k in pk) else str(i + 1)) for i, c in enumerate(cells)]
    by_key: dict[str, list[int]] = {}
    for i, k in enumerate(keys):
        by_key.setdefault(k, []).append(i)
    flags: dict[int, dict[str, dict]] = {}
    row_flags: dict[int, list[dict]] = {}
    unmatched: list[Mapping] = []
    for entry in ledger:
        if entry.get("entity") not in (entity, None, ""):
            continue
        pos = str(entry.get("record_position", "")).strip()
        idx = int(pos) - 1 if pos.isdigit() and 0 < int(pos) <= len(cells) else None
        if idx is None:
            hit = by_key.get(str(entry.get("record_ref", "")))
            idx = hit[0] if hit else None
        if idx is None:
            unmatched.append(entry)
            continue
        flag, field = cell_flag(entry), entry.get("field", "")
        column = field if field in cells[idx] else next((c for c in columns if field and c.startswith(field + ".")), None)
        if column:
            flags.setdefault(idx, {})[column] = flag
        else:
            row_flags.setdefault(idx, []).append(flag)
    flagged = sorted(set(flags) | set(row_flags))[:flagged_cap]
    chosen = flagged if only_flagged else sorted(set(range(min(first, len(cells)))) | set(flagged))
    table_rows = [{"key": keys[i], "position": i + 1, "cells": cells[i], "flags": flags.get(i, {}),
                   "rowFlags": row_flags.get(i, [])} for i in chosen]
    return {"entity": entity, "columns": columns, "rows": table_rows, "totalRows": len(cells)}, unmatched

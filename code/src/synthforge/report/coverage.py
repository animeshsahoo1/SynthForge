"""Constraint coverage: which of the schema's constraints a pack's planted defects actually test.

Every constraint the schema states becomes one line (entity, field, check): a field's type, required,
enum, pattern, length, range, array size and uniqueness; each entity's primary key and "no duplicate
records"; each relationship's referential integrity; each rule. A constraint is *tested* when at least
one ledger row expects that check on that place. Checks of anomalies (outlier, time windows) are listed
apart: they test the data's shape, not a schema constraint.

    python -m synthforge.report.coverage path/to/pack [--schema schema.json] [--md out.md]
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path
from typing import Any, Iterable, Mapping


def constraints(schema: Mapping[str, Any]) -> list[dict]:
    """Every (entity, field, check) the schema promises, in schema order."""
    out: list[dict] = []

    def add(entity, field, check, source):
        out.append({"entity": entity, "field": field, "check": check, "source": source})

    def walk(entity, fields, prefix=""):
        for f in fields:
            path = prefix + f["name"]
            t = f.get("type", "string")
            add(entity, path, "type", f"{t} field")
            if f.get("required"):
                add(entity, path, "required", "required: true")
            items = f.get("items") or {}
            if f.get("enum") or items.get("enum"):
                add(entity, path, "enum", "enum")
            if f.get("pattern"):
                add(entity, path, "pattern", f"pattern {f['pattern']}")
            if f.get("min_length") is not None or f.get("max_length") is not None:
                add(entity, path, "length", f"length {f.get('min_length', 0)}..{f.get('max_length', '')}")
            if f.get("min") is not None or f.get("max") is not None:
                add(entity, path, "range", f"range {f.get('min', '')}..{f.get('max', '')}")
            if t == "array" and (f.get("min_items") is not None or f.get("max_items") is not None):
                add(entity, path, "array_size", f"items {f.get('min_items', 0)}..{f.get('max_items', '')}")
            if f.get("unique"):
                add(entity, path, "unique", "unique: true")
            if t == "object" and f.get("fields"):
                walk(entity, f["fields"], path + ".")

    for e in schema.get("entities", []):
        name = e["name"]
        if e.get("primary_key"):
            add(name, "/".join(e["primary_key"]), "primary_key_unique", "primary key")
        add(name, "", "duplicate_record", "no duplicate records")
        pk = e.get("primary_key") or []
        walk(name, [f for f in e.get("fields", [])])
        if len(pk) == 1:  # a single-column key is unique already: its own unique line would repeat the key's
            out[:] = [c for c in out if not (c["entity"] == name and c["field"] == pk[0] and c["check"] == "unique")]
    for r in schema.get("relationships", []):
        add(r["child"], "/".join(r["child_key"]), "referential_integrity",
            f"{r.get('relationship_id', '')} -> {r['parent']}")
    for r in schema.get("rules", []):
        field = r.get("target") or r.get("field") or r.get("left") or r.get("end") or ""
        add(r["entity"], field, f"rule:{r['rule_id']}", r.get("type", "rule"))
    return out


def _matches(c: dict, row: Mapping[str, str]) -> bool:
    if row.get("entity") != c["entity"]:
        return False
    check = row.get("expected_check", "")
    if check.startswith("range (array_size"):
        check = "range"
    if check != c["check"]:
        return False
    field = row.get("field") or ""
    if c["check"] in ("duplicate_record",) or c["check"].startswith("rule:"):
        return True
    if c["check"] in ("primary_key_unique", "referential_integrity"):
        keys = c["field"].split("/")
        return not field or field in keys or field == c["field"]
    return field == c["field"] or field.split("[")[0] == c["field"]


def coverage(schema: Mapping[str, Any], ledger: Iterable[Mapping[str, str]]) -> dict:
    rows = [r for r in ledger if r.get("expected_check") not in (None, "", "none")]
    lines = constraints(schema)
    used: set[int] = set()
    for c in lines:
        hits = [i for i, r in enumerate(rows) if _matches(c, r)]
        c["tested_by"] = len(hits)
        c["defects"] = sorted({rows[i]["defect_id"] for i in hits})
        used.update(hits)
    tested = sum(1 for c in lines if c["tested_by"])
    by_check: dict[str, dict] = {}
    for c in lines:
        b = by_check.setdefault(c["check"].split(":")[0] + (":*" if c["check"].startswith("rule:") else ""),
                                {"constraints": 0, "tested": 0})
        b["constraints"] += 1
        b["tested"] += bool(c["tested_by"])
    other: dict[str, int] = {}
    for i, r in enumerate(rows):
        if i not in used:
            other[r["expected_check"]] = other.get(r["expected_check"], 0) + 1
    return {
        "constraints": len(lines), "tested": tested,
        "coverage_pct": round(100 * tested / len(lines), 1) if lines else 100.0,
        "by_check": dict(sorted(by_check.items())),
        "untested": [{k: c[k] for k in ("entity", "field", "check", "source")} for c in lines if not c["tested_by"]],
        "lines": lines,
        "ledger_rows_outside_constraints": dict(sorted(other.items())),
    }


def to_markdown(report: dict, title: str = "Constraint coverage") -> str:
    out = [f"# {title}", "",
           f"**{report['tested']} of {report['constraints']} constraints tested ({report['coverage_pct']}%).**", "",
           "| Check | Constraints | Tested |", "|---|---:|---:|"]
    out += [f"| {k} | {v['constraints']} | {v['tested']} |" for k, v in report["by_check"].items()]
    out += ["", "| Entity | Field | Check | From | Tested by |", "|---|---|---|---|---|"]
    for c in report["lines"]:
        by = f"{c['tested_by']} ({', '.join(c['defects'])})" if c["tested_by"] else "not tested"
        out.append(f"| {c['entity']} | {c['field'] or '(record)'} | {c['check']} | {c['source']} | {by} |")
    if report["ledger_rows_outside_constraints"]:
        out += ["", "Ledger rows that test the data's shape rather than a schema constraint: "
                + ", ".join(f"{k} {v}" for k, v in report["ledger_rows_outside_constraints"].items()) + "."]
    return "\n".join(out) + "\n"


def read_ledger(pack: Path) -> list[dict]:
    path = pack / "output" / "anomaly_ledger.csv"
    if not path.is_file():
        path = pack / "anomaly_ledger.csv"
    with open(path, encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def pack_schema(pack: Path) -> dict:
    for p in sorted((pack / "input").glob("*.json")):
        data = json.loads(p.read_text(encoding="utf-8"))
        if isinstance(data, dict) and "entities" in data:
            return data
    raise FileNotFoundError(f"no schema in {pack / 'input'}; pass --schema")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Which schema constraints a pack's defects test.")
    ap.add_argument("pack", type=Path)
    ap.add_argument("--schema", type=Path)
    ap.add_argument("--md", type=Path, help="also write a Markdown report here")
    args = ap.parse_args(argv)
    schema = json.loads(args.schema.read_text(encoding="utf-8")) if args.schema else pack_schema(args.pack)
    report = coverage(schema, read_ledger(args.pack))
    if args.md:
        args.md.write_text(to_markdown(report), encoding="utf-8")
    print(json.dumps({k: v for k, v in report.items() if k != "lines"}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())

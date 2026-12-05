"""Check scorer ("test your tests"): score someone's own validation results against a pack's answer key.

Give it a pack and the rows your checks flagged (CSV or JSON: ``entity`` plus ``record_ref`` or
``record_position``, optionally ``field`` and ``check``). It says which planted defects you caught, which
you missed, and which flags were false alarms (a clean row, or a boundary row that is valid on purpose),
with recall per defect type and overall precision.

    python -m synthforge.report.scorer path/to/pack my_findings.csv [--md score.md]
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path
from typing import Any, Iterable, Mapping

from .coverage import read_ledger


def read_findings(path: Path) -> list[dict]:
    text = path.read_text(encoding="utf-8-sig")
    if path.suffix.lower() in (".json", ".jsonl"):
        if path.suffix.lower() == ".jsonl":
            return [json.loads(line) for line in text.splitlines() if line.strip()]
        data = json.loads(text)
        return data.get("findings", data) if isinstance(data, dict) else data
    return list(csv.DictReader(text.splitlines()))


def _same_place(finding: Mapping[str, Any], row: Mapping[str, str]) -> bool:
    if str(finding.get("entity", "")) != row.get("entity"):
        return False
    pos, ref = finding.get("record_position"), finding.get("record_ref")
    ledger_pos = str(row.get("record_position") or "")
    if pos not in (None, "") and ledger_pos.isdigit():
        if str(pos) != ledger_pos:
            return False
    elif ref not in (None, ""):          # API case ids and pipeline file:line positions: match by record_ref
        if str(ref) != str(row.get("record_ref")):
            return False
    else:
        return False
    check = str(finding.get("check") or "")
    if check.startswith("rule:") and check == row.get("expected_check"):
        return True                       # a rule finding names the rule's field; the ledger the field it broke
    field = finding.get("field")
    if field and row.get("field"):
        return str(field) == row["field"] or row["field"].startswith(str(field) + ".") \
            or str(field).startswith(row["field"] + ".")
    return True


def score(ledger: Iterable[Mapping[str, str]], findings: Iterable[Mapping[str, Any]]) -> dict:
    ledger = list(ledger)
    findings = [f for f in findings if f]
    expected = [r for r in ledger if r.get("case_class") in ("bad", "anomaly") and r.get("expected_check") != "none"]
    boundary = [r for r in ledger if r.get("case_class") == "boundary_valid"]
    invalid = [f for f in findings if not f.get("entity") or (f.get("record_ref") in (None, "")
                                                            and f.get("record_position") in (None, ""))]
    usable = [f for f in findings if f not in invalid]
    caught, wrong_check = set(), []
    finding_hit = [False] * len(usable)
    for i, row in enumerate(expected):
        for j, f in enumerate(usable):
            if _same_place(f, row):
                caught.add(i)
                finding_hit[j] = True
                if f.get("check") and str(f["check"]) != row.get("expected_check"):
                    wrong_check.append({"ledger_id": row.get("ledger_id"), "expected": row.get("expected_check"),
                                        "reported": f["check"]})
    on_boundary, on_clean = [], []
    for j, f in enumerate(usable):
        if finding_hit[j]:
            continue
        (on_boundary if any(_same_place(f, b) for b in boundary) else on_clean).append(dict(f))
    per_type: dict[str, dict] = {}
    for i, row in enumerate(expected):
        t = per_type.setdefault(row["defect_id"], {"planted": 0, "caught": 0})
        t["planted"] += 1
        t["caught"] += i in caught
    for t in per_type.values():
        t["recall"] = round(t["caught"] / t["planted"], 4)
    hits = sum(finding_hit)
    return {
        "planted": len(expected), "caught": len(caught), "missed": len(expected) - len(caught),
        "recall": round(len(caught) / len(expected), 4) if expected else 1.0,
        "findings": len(findings), "findings_on_planted_defects": hits,
        "false_alarms": len(on_boundary) + len(on_clean),
        "precision": round(hits / len(usable), 4) if usable else 1.0,
        "flagged_valid_boundary_rows": on_boundary, "flagged_clean_rows": on_clean,
        "unusable_findings": invalid, "wrong_check_name": wrong_check,
        "missed_defects": [{k: expected[i].get(k) for k in ("ledger_id", "defect_id", "entity", "record_ref",
                                                            "record_position", "field", "expected_check")}
                           for i in range(len(expected)) if i not in caught],
        "by_defect_type": dict(sorted(per_type.items())),
    }


def to_markdown(result: dict) -> str:
    out = ["# Check score", "",
           f"- Planted defects: **{result['planted']}**; caught **{result['caught']}**, missed **{result['missed']}** "
           f"(recall {result['recall']:.0%})",
           f"- Your findings: **{result['findings']}**; on planted defects {result['findings_on_planted_defects']}, "
           f"false alarms {result['false_alarms']} (precision {result['precision']:.0%})",
           f"- Valid boundary rows flagged by mistake: {len(result['flagged_valid_boundary_rows'])}", "",
           "| Defect type | Planted | Caught | Recall |", "|---|---:|---:|---:|"]
    out += [f"| {k} | {v['planted']} | {v['caught']} | {v['recall']:.0%} |" for k, v in result["by_defect_type"].items()]
    if result["missed_defects"]:
        out += ["", "## Missed", "", "| Ledger | Defect | Entity | Record | Field | Expected check |",
                "|---|---|---|---|---|---|"]
        out += [f"| {m['ledger_id']} | {m['defect_id']} | {m['entity']} | {m['record_ref']} | {m['field'] or ''} | "
                f"{m['expected_check']} |" for m in result["missed_defects"]]
    return "\n".join(out) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Score your own checks against a pack's anomaly ledger.")
    ap.add_argument("pack", type=Path)
    ap.add_argument("findings", type=Path)
    ap.add_argument("--md", type=Path)
    args = ap.parse_args(argv)
    result = score(read_ledger(args.pack), read_findings(args.findings))
    if args.md:
        args.md.write_text(to_markdown(result), encoding="utf-8")
    print(json.dumps({k: v for k, v in result.items() if k not in ("flagged_clean_rows",)}, indent=2))
    return 0 if result["missed"] == 0 and result["false_alarms"] == 0 else 1


if __name__ == "__main__":
    sys.exit(main())

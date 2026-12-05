"""Small end-to-end demo: about 50 rows, defects added from rules, everything written to files you can read.

    python scripts/demo_small_defects.py                 # seed from the config
    python scripts/demo_small_defects.py --seed 7        # another seed
    python scripts/demo_small_defects.py --out my_folder

Writes into demo_output/small_defects/:
    report.txt              what was asked, what happened, every table with the changed cells marked, and the checks
    anomaly_ledger.csv      one line per changed row: what, where, original, injected, which check should catch it
    <table>.csv             the table after the defects
    <table>_clean.csv       the table before the defects

The script then checks its own work (section 6 of the report) and exits with 1 if any check fails.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import defaultdict
from datetime import date, datetime, timezone
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "code" / "src"))

from synthforge.defects.ledger.format import format_field  # noqa: E402
from synthforge.generate import resolve_volumes  # noqa: E402
from synthforge.generate.conformance import check_rows  # noqa: E402
from synthforge.model import Config, Schema  # noqa: E402
from synthforge.planner import make_plan  # noqa: E402

LEDGER_COLUMNS = ["ledger_id", "pack_id", "config_rule_id", "case_class", "defect_id", "entity", "record_ref",
                  "record_position", "field", "original_value", "injected_value", "expected_check", "notes"]
ABSENT = "<absent>"


def cell(value, width=22) -> str:
    """A value as short readable text."""
    if value is None:
        return "-"
    if isinstance(value, datetime):
        value = value.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ") if value.tzinfo else value.isoformat()
    elif isinstance(value, (date, Decimal, bool)):
        value = str(value).lower() if isinstance(value, bool) else str(value)
    elif isinstance(value, (list, dict)):
        value = json.dumps(value, default=str)
    text = str(value)
    if len(text) == 36 and text.count("-") == 4:  # a uuid: the first 8 characters are enough to tell rows apart
        return text[:8] + ".."
    return text if len(text) <= width else text[:width - 2] + ".."


def table(columns, rows, marks) -> list[str]:
    """Aligned text table; `marks[i]` is a note appended to row i (and its changed cells are wrapped in [ ])."""
    body = [[("[" + r["text"] + "]") if r["changed"] else r["text"] for r in row] for row in rows]
    widths = [max(len(c), *(len(b[i]) for b in body)) if body else len(c) for i, c in enumerate(columns)]
    line = lambda parts: "  " + "  ".join(p.ljust(w) for p, w in zip(parts, widths))
    out = [line(columns), line(["-" * w for w in widths])]
    for b, note in zip(body, marks):
        out.append(line(b) + (f"   <== {note}" if note else ""))
    return out


def write_csv(path: Path, columns, rows) -> None:
    with open(path, "w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(columns)
        for row in rows:
            writer.writerow(["" if row.get(c) is None else cell_full(row[c]) for c in columns])  # empty cell = null


def cell_full(value) -> str:
    if isinstance(value, datetime):
        return value.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ") if value.tzinfo else value.isoformat()
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (list, dict)):
        return json.dumps(value, default=str)
    return str(value)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--config", default=str(ROOT / "samples" / "etl" / "config_small_defects.json"))
    ap.add_argument("--schema", default=str(ROOT / "samples" / "etl" / "library_loans.canonical.json"))
    ap.add_argument("--seed", help="override the seed")
    ap.add_argument("--out", default=str(ROOT / "demo_output" / "small_defects"))
    args = ap.parse_args()

    raw_schema = json.loads(Path(args.schema).read_text(encoding="utf-8"))
    raw_config = json.loads(Path(args.config).read_text(encoding="utf-8"))
    if args.seed is not None:
        raw_config["seed"] = int(args.seed) if args.seed.lstrip("-").isdigit() else args.seed
    schema, config = Schema.model_validate(raw_schema), Config.model_validate(raw_config)
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)

    counts = resolve_volumes(raw_schema, raw_config)
    plan = make_plan(raw_schema, raw_config)
    clean, rows, ledger = plan.clean_rows, plan.rows, plan.ledger
    by_position = defaultdict(list)
    for entry in ledger:
        by_position[(entry["entity"], int(entry["record_position"]))].append(entry)

    report: list[str] = []
    say = report.append
    rule = "=" * 100

    # ---- 1. what was asked ------------------------------------------------------------------------------
    say(rule); say("SMALL DEMO: generate, add defects from rules, check the result"); say(rule)
    say(f"schema  : {schema.title}  ({len(schema.entities)} tables, {len(schema.relationships)} relationships, "
        f"{len(schema.rules)} rules)")
    say(f"config  : {config.config_id}   seed = {config.seed!r}")
    say(""); say("1. WHAT WAS ASKED")
    say(f"   rows generated per table (before defects): {counts}   total = {sum(counts.values())}")
    say("   defect rules (each: count 1, one defect per row):")
    for d in raw_config["defects"]:
        target = ".".join(str(v) for k, v in d["target"].items() if k in ("entity", "field")) or ""
        extra = f" rule {d['target']['rule']}" if "rule" in d["target"] else ""
        say(f"     {d['id']:4s} {d['defect_id']:30s} on {target}{extra}  x{d.get('count', 1)}")
    for b in raw_config.get("boundary_cases", []):
        say(f"     {b['id']:4s} {'BOUNDARY_VALUE':30s} on {b['target']['entity']}.{b['target']['field']}  "
            f"side={b['params']['side']} (valid on purpose, must NOT fail)")

    # ---- 2. result summary --------------------------------------------------------------------------------
    say(""); say("2. REQUESTED AGAINST GENERATED")
    say(f"   {'table':15s} {'rows before':>11s} {'rows after':>10s} {'bad rows':>9s} {'anomaly':>8s} {'boundary':>9s} {'valid rows':>11s}")
    for m in plan.report["quality_mix"]:
        say(f"   {m['entity']:15s} {len(clean[m['entity']]):11d} {m['records']:10d} {m['bad_rows']:9d} "
            f"{m['anomaly_rows']:8d} {m['boundary_rows']:9d} {m['valid_records']:11d}")
    say("   not delivered: " + ("nothing, every requested defect was applied" if not plan.shortfalls else
                               "; ".join(f"{s['rule_id']} {s['defect_id']} ({s['reason']})" for s in plan.shortfalls)))

    # ---- 3. ledger -------------------------------------------------------------------------------------------
    say(""); say(f"3. THE ANOMALY LEDGER ({len(ledger)} rows): what changed, where, and the check that should catch it")
    say(f"   {'rule':4s} {'class':14s} {'defect':30s} {'where':28s} {'original':20s} {'injected':20s} should fail")
    for e in sorted(ledger, key=lambda e: (e["config_rule_id"])):
        where = f"{e['entity']}[{e['record_position']}]" + (f".{e['field']}" if e["field"] else "")
        say(f"   {e['config_rule_id']:4s} {e['case_class']:14s} {e['defect_id']:30s} {where[:28]:28s} "
            f"{e['original_value'][:20]:20s} {e['injected_value'][:20]:20s} {e['expected_check']}")

    # ---- 4. tables ---------------------------------------------------------------------------------------------
    say(""); say("4. THE TABLES AFTER THE DEFECTS    ([value] = changed cell, <== = the ledger row; uuids shortened to 8 characters)")
    for entity in schema.entities:
        columns = [f.name for f in entity.fields]
        shown, marks = [], []
        for position, row in enumerate(rows[entity.name], start=1):
            entries = by_position.get((entity.name, position), [])
            changed = {e["field"] for e in entries if e["field"]}
            shown.append([{"text": ABSENT if c not in row else cell(row[c]), "changed": c in changed or
                           (not e_field_known(entries) and bool(entries) and c == columns[0])} for c in columns])
            marks.append("; ".join(f"{e['config_rule_id']} {e['defect_id']}" + (f" ({e['field']})" if e["field"] else " (whole row)")
                                   + (f" should fail: {e['expected_check']}" if e["expected_check"] != "none" else " valid, must not fail")
                                   for e in entries))
        say(""); say(f"   {entity.name}  ({len(rows[entity.name])} rows, {sum(1 for m in marks if m)} touched)")
        report.extend(table(columns, shown, marks))

    # ---- files ----------------------------------------------------------------------------------------------
    for entity in schema.entities:
        columns = [f.name for f in entity.fields]
        write_csv(out_dir / f"{entity.name}.csv", columns, rows[entity.name])
        write_csv(out_dir / f"{entity.name}_clean.csv", columns, clean[entity.name])
    with open(out_dir / "anomaly_ledger.csv", "w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, LEDGER_COLUMNS, lineterminator="\n")
        writer.writeheader(); writer.writerows(ledger)

    # ---- 5/6. checks --------------------------------------------------------------------------------------------
    results: list[tuple[bool, str]] = []

    def check(ok: bool, text: str) -> None:
        results.append((bool(ok), text))

    check(not plan.shortfalls and {e["config_rule_id"] for e in ledger} ==
          {d["id"] for d in raw_config["defects"]} | {b["id"] for b in raw_config.get("boundary_cases", [])},
          "every requested rule was applied (no shortfall)")
    check(all(1 <= int(e["record_position"]) <= len(rows[e["entity"]]) for e in ledger),
          "every ledger position points at a real row of that table")
    field_entries = [e for e in ledger if e["field"]]
    wrong_injected = [e for e in field_entries
                      if format_field(rows[e["entity"]][int(e["record_position"]) - 1], e["field"],
                                      schema.entity(e["entity"]).field(e["field"])) != e["injected_value"]]
    check(not wrong_injected, f"the injected value in the ledger equals the value in the data ({len(field_entries)} field changes)")
    clean_by_id = {entity: {r["_row_id"]: r for r in rs} for entity, rs in clean.items()}
    wrong_original = [e for e in field_entries
                      if e["defect_id"] != "DUPLICATE_KEY"
                      and format_field(clean_by_id[e["entity"]][rows[e["entity"]][int(e["record_position"]) - 1]["_row_id"]],
                                       e["field"], schema.entity(e["entity"]).field(e["field"])) != e["original_value"]]
    check(not wrong_original, "the original value in the ledger equals the value before the defect")

    derived = {(r.entity, r.model_extra["target"]) for r in schema.rules if r.type in ("derived_product", "derived_sum")}
    changed_untouched = []
    for entity, rs in rows.items():
        for position, row in enumerate(rs, start=1):
            if (entity, position) in by_position:
                continue
            skip = {"_position"} | {f for (e, f) in derived if e == entity}
            before = clean_by_id[entity][row["_row_id"]]
            if {k: v for k, v in row.items() if k not in skip} != {k: v for k, v in before.items() if k not in skip}:
                changed_untouched.append(f"{entity}[{position}]")
    check(not changed_untouched, "rows the ledger does not mention are identical to the clean rows "
                                 "(except totals recalculated after an anomaly)")

    problems = [p for p in check_rows(schema, rows, config) if "_position/_row_id" not in p]
    at_row = defaultdict(list)
    table_wide = []
    for p in problems:
        if "[" in p.split(":")[0].split(" ")[0]:
            entity, rest = p.split("[", 1)
            at_row[(entity, int(rest.split("]", 1)[0]))].append(p)
        else:
            table_wide.append(p)
    named = set(by_position)
    check(all(key in named for key in at_row), "an independent accuracy check finds problems ONLY on rows the ledger names "
                                               f"({len(at_row)} rows with problems, {len(named)} rows in the ledger)")
    missed = []
    for e in ledger:
        key = (e["entity"], int(e["record_position"]))
        if e["case_class"] != "bad":
            continue
        if e["defect_id"] in ("DUPLICATE_KEY", "DUPLICATE_RECORD"):
            if not any("repeated" in p and p.startswith(e["entity"]) for p in table_wide):
                missed.append(f"{e['config_rule_id']} {e['defect_id']}")
        elif not at_row.get(key):
            missed.append(f"{e['config_rule_id']} {e['defect_id']} at {key[0]}[{key[1]}]")
    n_bad = sum(1 for e in ledger if e["case_class"] == "bad")
    check(not missed, f"the independent check catches every bad defect ({n_bad} of {n_bad}); missed: {missed or 'none'}")
    valid_marked = [e for e in ledger if e["case_class"] != "bad" and at_row.get((e["entity"], int(e["record_position"])))]
    check(not valid_marked, "anomaly and boundary rows are valid: the independent check finds nothing wrong with them")
    again = make_plan(raw_schema, raw_config)
    check(again.rows == plan.rows and again.ledger == plan.ledger, "running again with the same seed gives identical data and ledger")
    total_rows = sum(len(r) for r in rows.values())
    bad_rows = len({k for k in named if any(e["case_class"] == "bad" for e in by_position[k])})
    check(total_rows - len(at_row) > 0, f"good rows remain: {total_rows - bad_rows} of {total_rows} rows are untouched or valid")

    say(""); say("5. WHAT THE INDEPENDENT CHECK SAW ON EACH LEDGER ROW")
    say("   The data comes from module 1 (generator), the defects from module 2 (engine). The check is a third, independent")
    say("   program (generate/conformance.py) that re-reads the schema and tests every value, key and rule. For each row the")
    say("   ledger names, this is everything it reported. More than one line means the defect also broke something that")
    say("   depends on it (for example a bad 'days' also makes line_fee = days x daily_fee untrue); the ledger lists the cause.")
    for (entity, position) in sorted(named):
        entries = by_position[(entity, position)]
        label = ", ".join(f"{e['config_rule_id']} {e['defect_id']}" for e in entries)
        seen = at_row.get((entity, position), [])
        say(f"   {entity}[{position}]  ledger: {label}")
        if not seen:
            say("        check reports: nothing" + ("  (as it should: valid on purpose)" if entries[0]["case_class"] != "bad" else
                                                  "  (a table-wide problem, listed below)" if entries[0]["field"] == "" else ""))
        for line in seen:
            say(f"        check reports: {line.split(': ', 1)[1] if ': ' in line else line}")
    if table_wide:
        say("   table-wide findings (no single row): " + "; ".join(table_wide))
    say(""); say("6. CHECKS")
    for ok, text in results:
        say(f"   [{'PASS' if ok else 'FAIL'}] {text}")
    passed = sum(1 for ok, _ in results if ok)
    say(""); say(f"   RESULT: {passed} of {len(results)} checks passed" + ("   -> IT WORKS" if passed == len(results) else "   -> SOMETHING IS WRONG"))
    say(rule)

    text = "\n".join(report) + "\n"
    (out_dir / "report.txt").write_text(text, encoding="utf-8")
    print(f"wrote {out_dir / 'report.txt'}")
    print(f"      {out_dir / 'anomaly_ledger.csv'} and {2 * len(schema.entities)} table files (<table>.csv, <table>_clean.csv)")
    print(f"rows: {total_rows} after defects ({sum(counts.values())} before)   ledger rows: {len(ledger)}")
    for ok, line in results:
        print(f"  [{'PASS' if ok else 'FAIL'}] {line}")
    print(f"RESULT: {passed} of {len(results)} checks passed")
    return 0 if passed == len(results) else 1


def e_field_known(entries) -> bool:
    """True when the row's ledger entries name a field (so only that cell is marked, not the whole row)."""
    return any(e["field"] for e in entries)


if __name__ == "__main__":
    sys.exit(main())

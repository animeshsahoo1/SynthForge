"""See the defects: generate the data, inject the defects, show what changed and which check should catch it.

    cd code
    python -m synthforge.planner ../samples/etl/config_defects.json
    python -m synthforge.planner ../samples/etl/config_defects.json --seed 7 --limit 60
    python -m synthforge.planner ../samples/etl/config_defects.json --out ../preview

A viewing tool. The real ledger and data files are written by module 3's runner.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

from synthforge.generate import ConfigError
from synthforge.generate.__main__ import _find, _json_default
from synthforge.planner import make_plan
from synthforge.schema_service import SchemaImportError, import_schema
from synthforge.schema_service.canonical import read_source

LEDGER_COLUMNS = ["ledger_id", "pack_id", "config_rule_id", "case_class", "defect_id", "entity", "record_ref",
                  "record_position", "field", "original_value", "injected_value", "expected_check", "notes"]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m synthforge.planner", description=__doc__.split("\n\n")[0])
    ap.add_argument("config", help="generation config JSON with quality_mix and defects")
    ap.add_argument("--schema", help="schema file; default: the one named in the config")
    ap.add_argument("--seed", help="override the seed")
    ap.add_argument("--limit", type=int, default=40, help="ledger rows to show (default 40, 0 = all)")
    ap.add_argument("--out", help="write ledger.csv and the injected tables to this folder")
    args = ap.parse_args(argv)

    try:
        config_path = Path(args.config)
        raw = json.loads(read_source(config_path))
        if args.seed is not None:
            raw["seed"] = int(args.seed) if args.seed.lstrip("-").isdigit() else args.seed
        schema_path = Path(args.schema) if args.schema else _find(raw["schema"]["path"], config_path.resolve().parent)
        schema = import_schema(schema_path).schema
        plan = make_plan(schema, raw)
    except (SchemaImportError, ConfigError) as exc:
        print("INPUT PROBLEMS (nothing generated):")
        for problem in exc.problems:
            print(f"  - {problem}")
        return 2
    except (OSError, ValueError, KeyError, NotImplementedError) as exc:
        print(f"Cannot continue: {exc}")
        return 2

    print(f"config : {raw.get('config_id', config_path.name)}  seed={raw.get('seed')!r}  profile={raw.get('profile')}")
    print("\nrequested against generated (one defect per row):")
    print(f"  {'table':16s} {'rows':>5s} {'bad':>4s} {'anomaly':>8s} {'valid':>6s}")
    for m in plan.report["quality_mix"]:
        print(f"  {m['entity']:16s} {m['records']:5d} {m['bad_rows']:4d} {m['anomaly_rows']:8d} {m['valid_records']:6d}")
    if plan.shortfalls:
        print("\nnot delivered:")
        for s in plan.shortfalls:
            print(f"  {s['rule_id']} {s['defect_id']}: {s['actual']} of {s['requested']} ({s['reason']})")
    else:
        print("\nnot delivered: nothing, every requested defect was applied")

    shown = plan.ledger if args.limit == 0 else plan.ledger[:args.limit]
    print(f"\nledger: {len(plan.ledger)} rows (showing {len(shown)})")
    print(f"  {'rule':4s} {'class':8s} {'defect':30s} {'where':26s} {'original':18s} {'injected':18s} should fail")
    for e in shown:
        where = f"{e['entity']}[{e['record_position']}].{e['field']}" if e["field"] else f"{e['entity']}[{e['record_position']}]"
        print(f"  {e['config_rule_id']:4s} {e['case_class']:8s} {e['defect_id']:30s} {where[:26]:26s} "
              f"{e['original_value'][:18]:18s} {e['injected_value'][:18]:18s} {e['expected_check']}")
    by_check = {}
    for e in plan.ledger:
        by_check[e["expected_check"]] = by_check.get(e["expected_check"], 0) + 1
    print("\nexpected failures by check:", dict(sorted(by_check.items())))

    if args.out:
        out = Path(args.out)
        out.mkdir(parents=True, exist_ok=True)
        with open(out / "ledger.csv", "w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, LEDGER_COLUMNS, lineterminator="\n")
            writer.writeheader()
            writer.writerows(plan.ledger)
        for name, rows in plan.rows.items():
            clean = [{k: v for k, v in r.items() if not k.startswith("_")} for r in rows]
            (out / f"{name}.json").write_text(json.dumps(clean, indent=2, default=_json_default), encoding="utf-8")
        print(f"\nwrote ledger.csv and {len(plan.rows)} tables to {out.resolve()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

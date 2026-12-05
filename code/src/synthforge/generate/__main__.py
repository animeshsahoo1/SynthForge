"""Preview module 1 from the command line: import, check, generate, verify, show sample rows.

    cd code
    python -m synthforge.generate ../samples/etl/config.json
    python -m synthforge.generate ../samples/etl/config.json --seed 7 --profile sparse --rows 5
    python -m synthforge.generate ../samples/etl/config.json --schema ../samples/etl/library_loans.sql
    python -m synthforge.generate ../samples/etl/config.json --out ../preview

This is a viewing tool only. The real files (CSV, JSON, ...) are written by module 3's writers.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

from synthforge.generate import ConfigError, GenerationContext, _models, generate, resolve_volumes
from synthforge.generate.conformance import check_rows
from synthforge.schema_service import SchemaImportError, import_schema
from synthforge.schema_service.canonical import read_source


def _find(path: str, config_dir: Path) -> Path:
    """The config's schema path is relative to the repo root; try here, next to the config, and upwards."""
    for base in (Path.cwd(), config_dir, *config_dir.parents):
        if (base / path).is_file():
            return base / path
    raise SchemaImportError([f"(schema) cannot find {path!r}; pass --schema"])


def _show(value) -> str:
    if value is None:
        return "-"
    if isinstance(value, (list, dict)):
        return json.dumps(value, default=str)
    return str(value)


def _table(rows: list[dict], width: int = 22) -> str:
    columns = [c for c in rows[0] if not c.startswith("_")]
    cells = [[_show(r[c])[:width] for c in columns] for r in rows]
    widths = [max(len(c), *(len(row[i]) for row in cells)) for i, c in enumerate(columns)]
    line = lambda parts: "  " + "  ".join(p.ljust(w) for p, w in zip(parts, widths))
    return "\n".join([line(columns), line(["-" * w for w in widths]), *(line(row) for row in cells)])


def _json_default(value):
    if isinstance(value, (Decimal, date, datetime)):
        return str(value) if isinstance(value, Decimal) else value.isoformat()
    raise TypeError(type(value).__name__)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m synthforge.generate", description=__doc__.split("\n\n")[0])
    ap.add_argument("config", help="generation config JSON")
    ap.add_argument("--schema", help="schema file (.json or .sql); default: the one named in the config")
    ap.add_argument("--seed", help="override the seed (number or text)")
    ap.add_argument("--profile", help="override the profile, e.g. sparse")
    ap.add_argument("--rows", type=int, default=3, help="sample rows to show per table (default 3)")
    ap.add_argument("--out", help="also write each table to <out>/<table>.json")
    args = ap.parse_args(argv)

    try:
        config_path = Path(args.config)
        raw = json.loads(read_source(config_path))
        if args.seed is not None:
            raw["seed"] = int(args.seed) if args.seed.lstrip("-").isdigit() else args.seed
        if args.profile:
            raw["profile"] = args.profile
        schema_path = Path(args.schema) if args.schema else _find(raw["schema"]["path"], config_path.resolve().parent)

        print(f"schema : {schema_path.name}")
        imported = import_schema(schema_path)
        schema = imported.schema
        rels = ", ".join(f"{r.relationship_id} {r.parent}->{r.child} ({r.cardinality}{', optional' if r.optional_parent else ''})"
                         for r in schema.relationships)
        print(f"         {len(schema.entities)} tables, {len(schema.relationships)} relationships, "
              f"{len(schema.rules)} rules: {', '.join(r.rule_id for r in schema.rules) or 'none'}")
        print(f"         {rels}")
        for note in imported.report.guesses:
            print(f"  guessed      {note}")
        for note in imported.report.skipped:
            print(f"  NOT imported {note}")

        schema, config = _models(schema, raw)  # bad config values become a readable list of problems
        counts = resolve_volumes(schema, config)
        print(f"config : {config.config_id or config_path.name}  seed={config.seed!r}  profile={config.profile}")
        print(f"volumes: {counts}")

        started = time.perf_counter()
        ctx = GenerationContext(schema, config)
        data = {e.name: list(generate(schema, config, e.name, ctx)) for e in schema.entities}
        took = time.perf_counter() - started
    except (SchemaImportError, ConfigError) as exc:
        print("\nINPUT PROBLEMS (nothing generated):")
        for problem in exc.problems:
            print(f"  - {problem}")
        return 2
    except (OSError, ValueError, KeyError) as exc:
        print(f"\nCannot continue: {exc}")
        return 2

    total = sum(len(rows) for rows in data.values())
    print(f"\ngenerated {total:,} rows in {took:.2f}s ({total / max(took, 1e-9):,.0f} rows/s)")
    problems = check_rows(schema, data, config, counts=counts)
    if problems:
        print(f"ACCURACY CHECK: {len(problems)} problem(s)")
        for p in problems[:10]:
            print(f"  - {p}")
    else:
        print("ACCURACY CHECK: 0 problems (types, ranges, patterns, keys, foreign keys, rules, counts)")

    for name, rows in data.items():
        print(f"\n{name}  ({len(rows)} rows)")
        print(_table(rows[:args.rows]) if rows and args.rows > 0 else "  (not shown)" if rows else "  (no rows)")

    if args.out:
        out = Path(args.out)
        out.mkdir(parents=True, exist_ok=True)
        for name, rows in data.items():
            clean = [{k: v for k, v in r.items() if not k.startswith("_")} for r in rows]
            (out / f"{name}.json").write_text(json.dumps(clean, indent=2, default=_json_default), encoding="utf-8")
        print(f"\nwrote {len(data)} files to {out.resolve()}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())

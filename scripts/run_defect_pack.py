"""Run the engine on a sample pack's config.  python scripts/run_pack.py P02 [--seed N]"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "code" / "src"))

from synthforge.defects import engine  # noqa: E402
from synthforge.defects.adapters import api_rows, events, packs, schema as schemas  # noqa: E402
from synthforge.defects.catalog import load_catalog  # noqa: E402
from synthforge.defects.ledger import write_ledger  # noqa: E402
from synthforge.defects.providers import api, pipeline  # noqa: E402


def as_json(value):
    """JSON form of the values rows hold: decimals as numbers, real dates and timestamps as ISO text."""
    from datetime import date, datetime, timezone
    from decimal import Decimal
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, datetime):
        return (value.astimezone(timezone.utc) if value.tzinfo else value).strftime("%Y-%m-%dT%H:%M:%SZ")
    if isinstance(value, date):
        return value.isoformat()
    return str(value)


def write_json(path: Path, content) -> None:
    path.write_text(json.dumps(content, indent=2, default=as_json) + "\n", encoding="utf-8", newline="\n")


def run_api(pack, schema, config, catalog, out):
    rows = api_rows.read_api_pack(packs.pack_dir(pack), schema)
    result = api.run(schema, config, catalog, rows, packs.profile(config.profile), pack_id=pack)
    write_ledger(out / "anomaly_ledger.csv", result.ledger)
    write_json(out / "cases.json", result.cases)
    return result


def run_pipeline(pack, schema, config, catalog, out):
    factory = events.EventFactory(schema, config)
    drift = next((d for d in config.defects if d.defect_id == "SCHEMA_DRIFT" and "to_schema" in d.params), None)
    next_schema = schemas.load_schema(packs.SAMPLE / drift.params["to_schema"]) if drift else None
    result = pipeline.run(schema, config, catalog, factory.events(), packs.profile(config.profile),
                          new_event=factory.extra, next_schema=next_schema, pack_id=pack)
    write_ledger(out / "anomaly_ledger.csv", result.ledger)
    write_json(out / "checkpoint_log.json", result.checkpoints)
    for name, rows in result.partitions.items():
        path = out / name
        path.parent.mkdir(parents=True, exist_ok=True)
        text = "".join(json.dumps(r, default=as_json) + "\n" for r in rows)
        path.write_text(text, encoding="utf-8", newline="\n")
    return result


def run(pack: str, seed=None, out: Path | None = None):
    config = packs.pack_config(pack)
    if seed is not None:
        config.seed = seed
    schema = packs.pack_schema(pack)
    catalog = load_catalog(packs.SAMPLE / "02_generation_config" / "defect_catalog.json")
    out = out or ROOT / "out" / pack
    if config.mode == "api":
        return run_api(pack, schema, config, catalog, out)
    if config.mode == "pipeline":
        return run_pipeline(pack, schema, config, catalog, out)
    rows = packs.clean_rows(pack)
    plan = engine.make_plan(schema, config, catalog, rows, packs.profile(config.profile))
    result = engine.inject(schema, config, catalog, rows, plan, pack_id=pack)
    write_ledger(out / "anomaly_ledger.csv", result.ledger)
    write_json(out / "report.json", result.report)
    write_json(out / "rows.json", result.rows)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pack", help="P01 to P05, or a full pack folder name")
    parser.add_argument("--seed", type=int)
    args = parser.parse_args()
    names = [p.name for p in (packs.SAMPLE / "03_sample_packs").iterdir() if p.name.startswith(args.pack)]
    if len(names) != 1:
        parser.error(f"no single sample pack matches {args.pack!r}")
    result = run(names[0], args.seed)
    if hasattr(result, "checkpoints"):
        bad = len({e.record_position for e in result.ledger if e.case_class == "bad" and e.record_position})
        shortfalls = [vars(s) for s in result.shortfalls]
    elif hasattr(result, "cases"):
        bad = sum(c["case_class"] == "invalid" for c in result.cases)
        shortfalls = [vars(s) for s in result.shortfalls]
    else:
        bad = sum(m["bad_rows"] for m in result.report["quality_mix"])
        shortfalls = result.report["shortfalls"]
    print(f"{names[0]}: {len(result.ledger)} ledger rows, {bad} bad rows or cases, "
          f"{len(shortfalls)} shortfalls -> {ROOT / 'out' / names[0]}")
    for s in shortfalls:
        print(f"  {s['rule_id']} {s['defect_id']}: {s['actual']}/{s['requested']} ({s['reason']})")


if __name__ == "__main__":
    main()

"""Build a pipeline-mode pack with the real pipeline and print its batches: what each holds, and what was not done.

    python scripts/run_pipeline_pack.py                                     sample P03 as written
    python scripts/run_pipeline_pack.py samples/pipeline/config.json        the team's greenhouse stream
    python scripts/run_pipeline_pack.py --profile anomaly_rich              no defect rules: the profile picks them
    python scripts/run_pipeline_pack.py --profile negative --batches 5
    options: --seed N, --events N (per batch), --bad-pct N, --out folder

Writes the pack to <out>/<config id>/ (partitions, checkpoint log, ledger, manifest, quality report).
"""
import argparse
import json
import os
import shutil
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "code" / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from make_pack import load_schema, sample_root  # noqa: E402
from synthforge.planner import default_stages, make_pipeline_plan  # noqa: E402
from synthforge.runner import run  # noqa: E402
from synthforge.validate import validate  # noqa: E402


def configure(config: dict, args) -> dict:
    if args.profile:
        # Profile only: drop the named rules so the profile chooses (as in dataset mode).
        config["profile"] = args.profile
        config.pop("defects", None)
        config.pop("boundary_cases", None)
    if args.batches is not None:
        config["pipeline"]["batches"] = args.batches
    if args.events is not None:
        config["pipeline"]["events_per_batch"] = args.events
    if args.bad_pct is not None:
        config["quality_mix"] = {"dataset": {"bad_pct": args.bad_pct}}
    if args.seed is not None:
        config["seed"] = args.seed
    return config


def drift_schema(config: dict, samples: Path) -> dict | None:
    """The schema a SCHEMA_DRIFT rule names, if any (the engine derives one when none is named)."""
    for rule in config.get("defects", []):
        name = (rule.get("params") or {}).get("to_schema")
        if rule.get("defect_id") == "SCHEMA_DRIFT" and name:
            return load_schema({"schema": {"path": name}}, samples)
    return None


def build(config: dict, schema: dict, out: Path, newer: dict | None = None) -> dict:
    pack = out / str(config.get("pack_id") or config["config_id"])
    if pack.exists():
        shutil.rmtree(pack)
    result = run(schema, config, pack, default_stages(validate=lambda root: validate(root, schema, config)),
                 drift_schema=newer)
    plan = make_pipeline_plan(schema, config, newer)  # same seed, same plan: read here for batches and shortfalls
    batch_of = {log["file"]: log["checkpoint_id"] for log in plan.checkpoints}
    placed: dict = {}
    for entry in plan.ledger:
        where = batch_of.get(str(entry.record_position or "").rsplit(":", 1)[0], str(entry.record_ref))
        placed.setdefault(where, Counter())[entry.defect_id] += 1
    batches = [{"checkpoint": log["checkpoint_id"], "records": log["record_count"],
                "defects": dict(placed.pop(log["checkpoint_id"], {}))} for log in plan.checkpoints]
    batches += [{"checkpoint": name, "records": None, "defects": dict(found)} for name, found in placed.items()]
    return {"pack": str(pack), "ledger_rows": result.ledger_rows, "validator": result.manifest["results"]["summary"],
            "batches": sorted(batches, key=lambda b: b["checkpoint"]),
            "shortfalls": [s.__dict__ for s in plan.shortfalls], "suggested_checks": plan.suggested_checks}


def show(found: dict) -> None:
    summary = found["validator"]
    print(f"{found['pack']}\nledger {found['ledger_rows']}, validator {summary['status']} "
          f"(missed {summary['missed_defects']}, unexplained {summary['unexplained_findings']})\n")
    print("batch | records | planted")
    for b in found["batches"]:
        records = "not delivered" if b["records"] is None else b["records"]
        planted = ", ".join(f"{name} x{n}" for name, n in sorted(b["defects"].items())) or "-"
        print(f"  {b['checkpoint']} | {records} | {planted}")
    if found["shortfalls"]:
        print("\nNot done, and why:")
        for s in found["shortfalls"]:
            print(f"  {s['rule_id']} {s['defect_id']}: {s['reason']}")
    if found["suggested_checks"]:
        print("\nAdd to anomaly_checks to allow the refused anomalies:")
        for check in found["suggested_checks"]:
            print(f"  {json.dumps(check)}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("config", nargs="?", help="pipeline-mode generation config (default: sample pack P03)")
    parser.add_argument("--out", default=str(ROOT / "out"))
    parser.add_argument("--profile", help="use only this profile (the config's defect rules are dropped)")
    parser.add_argument("--batches", type=int)
    parser.add_argument("--events", type=int, help="events per batch")
    parser.add_argument("--bad-pct", type=float, help="bad share of the events")
    parser.add_argument("--seed", type=int)
    args = parser.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    samples = sample_root()
    os.environ["SYNTHFORGE_SAMPLES"] = str(samples)
    path = Path(args.config) if args.config else \
        next((samples / "03_sample_packs").glob("P03*/input/generation_config.json"))
    config = json.loads(path.read_text(encoding="utf-8"))
    if config.get("mode") != "pipeline":
        raise SystemExit(f"{path} is not a pipeline-mode config (mode {config.get('mode')!r})")
    schema = load_schema(config, samples)
    config = configure(config, args)
    found = build(config, schema, Path(args.out), drift_schema(config, samples))
    show(found)
    return 0 if found["validator"]["status"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())

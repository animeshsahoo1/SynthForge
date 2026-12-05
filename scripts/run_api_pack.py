"""Build an API-mode pack with the real pipeline and print its cases: what is sent, what should come back, and why.

    python scripts/run_api_pack.py                                  sample P04 as written
    python scripts/run_api_pack.py samples/api/config.json          the team's hotel sample
    python scripts/run_api_pack.py --profile negative               no defect rules: the profile picks them
    python scripts/run_api_pack.py --profile boundary --valid 20    values on limits (201) and just past them
    options: --seed N, --bad-pct N, --out folder

Writes the pack to <out>/<config id>/ (requests, responses, batch call, outcome sheet, ledger, manifest, quality report).
"""
import argparse
import csv
import json
import os
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "code" / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from make_pack import load_schema, sample_root  # noqa: E402
from synthforge.planner import default_stages, make_api_plan  # noqa: E402
from synthforge.runner import run  # noqa: E402
from synthforge.validate import validate  # noqa: E402


def configure(config: dict, args) -> dict:
    if args.profile:
        # Profile only: drop the named rules so the profile chooses (as in dataset mode).
        config["profile"] = args.profile
        config.pop("defects", None)
        config.pop("boundary_cases", None)
        for section, key in (("batch", "invalid_items_from"), ("response_contract_cases", "invalid_from")):
            if section in config["api"]:
                config["api"][section][key] = []
    if args.valid is not None:
        config["api"]["valid_cases"] = args.valid
    if args.bad_pct is not None:
        config["quality_mix"] = {"dataset": {"bad_pct": args.bad_pct}}
    if args.seed is not None:
        config["seed"] = args.seed
    return config


def build(config: dict, schema: dict, out: Path) -> dict:
    pack = out / str(config.get("pack_id") or config["config_id"])
    if pack.exists():
        shutil.rmtree(pack)
    result = run(schema, config, pack, default_stages(validate=lambda root: validate(root, schema, config)))
    with open(pack / "output" / "data" / "expected_validation_outcomes.csv", encoding="utf-8", newline="") as handle:
        outcomes = list(csv.DictReader(handle))
    plan = make_api_plan(schema, config)  # same seed, same plan: only read here for the shortfalls
    return {"pack": str(pack), "ledger_rows": result.ledger_rows, "validator": result.manifest["results"]["summary"],
            "outcomes": outcomes, "shortfalls": [s.__dict__ for s in plan.shortfalls],
            "boundary": sorted({e.record_ref for e in plan.ledger if e.case_class == "boundary_valid"}),
            "anomaly": sorted({e.record_ref for e in plan.ledger if e.case_class == "anomaly"})}


def show(found: dict) -> None:
    summary = found["validator"]
    print(f"{found['pack']}\nledger {found['ledger_rows']}, validator {summary['status']} "
          f"(missed {summary['missed_defects']}, unexplained {summary['unexplained_findings']})\n")
    print("case | endpoint | class | expected | errors | rules")
    for o in found["outcomes"]:
        tag = " (on a limit)" if o["case_id"] in found["boundary"] else " (flagged)" if o["case_id"] in found["anomaly"] else ""
        print(f"  {o['case_id']} | {o['endpoint']} | {o['case_class']}{tag} | {o['expected_status']} | "
              f"{o['expected_errors'] or '-'} | {o['config_rule_ids'] or '-'}")
    if found["shortfalls"]:
        print("\nNot done, and why:")
        for s in found["shortfalls"]:
            print(f"  {s['rule_id']} {s['defect_id']}: {s['reason']}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("config", nargs="?", help="API-mode generation config (default: sample pack P04)")
    parser.add_argument("--out", default=str(ROOT / "out"))
    parser.add_argument("--profile", help="use only this profile (the config's defect rules are dropped)")
    parser.add_argument("--valid", type=int, help="number of valid single requests (api.valid_cases)")
    parser.add_argument("--bad-pct", type=float, help="share of single requests that are invalid")
    parser.add_argument("--seed", type=int)
    args = parser.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    samples = sample_root()
    os.environ["SYNTHFORGE_SAMPLES"] = str(samples)
    path = Path(args.config) if args.config else \
        next((samples / "03_sample_packs").glob("P04*/input/generation_config.json"))
    config = json.loads(path.read_text(encoding="utf-8"))
    if config.get("mode") != "api":
        raise SystemExit(f"{path} is not an API-mode config (mode {config.get('mode')!r})")
    schema = load_schema(config, samples)
    found = build(configure(config, args), schema, Path(args.out))
    show(found)
    return 0 if found["validator"]["status"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())

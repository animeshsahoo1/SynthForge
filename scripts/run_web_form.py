"""Build a web form pack with the real pipeline and show its boundary pairs and form-style bad inputs.

    python scripts/run_web_form.py                                   the event registration form (sample P05), all of both
    python scripts/run_web_form.py path/to/config.json [--out out]    another form
    python scripts/run_web_form.py --pairs off --inputs off --keep    run a config exactly as written

Writes the usual pack to <out>/<config id>/ and, beside it, <config id>.web_form.json with the pairs, the inputs and
the shortfalls (for the preview; the pack itself is not changed).
"""
import argparse
import json
import os
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "code" / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from make_pack import load_schema, sample_root  # noqa: E402
from synthforge.planner import default_stages  # noqa: E402
from synthforge.runner import run  # noqa: E402
from synthforge.validate import validate  # noqa: E402

SPECIAL_ROWS = 160  # enough for every limit and every style on the sample form


def build(config: dict, schema: dict, out: Path) -> dict:
    """Run one config; returns the validator summary, pairs, inputs and shortfalls."""
    name = str(config.get("pack_id") or config["config_id"])
    pack = out / name
    if pack.exists():
        shutil.rmtree(pack)
    kept = {}
    stages = default_stages(validate=lambda root: validate(root, schema, config))
    plan_stage = stages.make_plan

    def make_plan(*args):
        kept["plan"] = plan_stage(*args)
        return kept["plan"]

    stages.make_plan = make_plan
    result = run(schema, config, pack, stages)
    report = kept["plan"].report
    found = {"pack": str(pack), "ledger_rows": result.ledger_rows, "validator": result.manifest["results"]["summary"],
             "pairs": report.get("pairs", []), "bad_inputs": report.get("bad_inputs", []),
             "shortfalls": report["shortfalls"]}
    (out / f"{name}.web_form.json").write_text(json.dumps(found, indent=2, ensure_ascii=False) + "\n",
                                               encoding="utf-8", newline="\n")
    return found


def show(found: dict) -> None:
    def short(side):
        if not side:
            return "-"
        value = side["value"] if len(side["value"]) <= 28 else f"{side['value'][:20]}... ({len(side['value'])} chars)"
        return f"{value!r}"

    summary = found["validator"]
    print(f"{found['pack']}\nledger {found['ledger_rows']}, validator {summary['status']} "
          f"(missed {summary['missed_defects']}, unexplained {summary['unexplained_findings']})")
    if found["pairs"]:
        print("\nBoundary pairs: limit | passes | fails | note")
        for p in found["pairs"]:
            print(f"  {p['entity']} {p['limit']} | {short(p['passes'])} | {short(p['fails'])} | {p['note']}")
    if found["bad_inputs"]:
        print("\nForm-style inputs: style | field | value | expected check")
        for i in found["bad_inputs"]:
            print(f"  {i['style']} | {i['field']} | {short(i)} | {i['expected_check']}")
    if found["shortfalls"]:
        print("\nNot done, and why:")
        for s in found["shortfalls"]:
            print(f"  {s['rule_id']}: {s['reason']}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("config", nargs="?", help="generation config (default: sample pack P05)")
    parser.add_argument("--out", default=str(ROOT / "out"))
    parser.add_argument("--pairs", choices=["within_budget", "all", "off"], default="all")
    parser.add_argument("--inputs", choices=["within_budget", "all", "off"], default="all")
    parser.add_argument("--rows", type=int, help=f"rows per entity (default {SPECIAL_ROWS} unless --keep)")
    parser.add_argument("--seed", type=int)
    parser.add_argument("--keep", action="store_true",
                        help="keep the config's own defects, boundary cases and volume")
    args = parser.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    samples = sample_root()
    os.environ["SYNTHFORGE_SAMPLES"] = str(samples)
    path = Path(args.config) if args.config else \
        next((samples / "03_sample_packs").glob("P05*/input/generation_config.json"))
    config = json.loads(path.read_text(encoding="utf-8"))
    schema = load_schema(config, samples)
    config["bad_inputs"] = args.inputs
    config["boundary_pairs"] = args.pairs
    if not args.keep:
        # Pairs are planned only when the config names no defects of its own.
        config.pop("defects", None)
        config.pop("boundary_cases", None)
        config["volume"] = {e["name"]: args.rows or SPECIAL_ROWS for e in schema["entities"]}
    elif args.rows:
        config["volume"] = {e["name"]: args.rows for e in schema["entities"]}
    if args.seed is not None:
        config["seed"] = args.seed
    found = build(config, schema, Path(args.out))
    show(found)
    return 0 if found["validator"]["status"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())

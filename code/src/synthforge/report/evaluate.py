"""Evaluation: run configs end to end and measure the pack against what was asked for.

    python -m synthforge.report.evaluate [configs...] [--root REPO] [--md docs/EVALUATION.md] [--json out.json]

With no configs it evaluates the four sample configs in samples/configs/. For each config it makes the pack
twice (same seed) and reports:

- schema conformance: share of rows the ledger did not touch that pass every check
  (validator findings that the ledger does not explain count against it);
- quality mix: rows asked for vs rows made, per defect rule, and the expected validity rate per entity
  (manifest) vs the validity rate the validator measured;
- anomaly accuracy: the validator's findings scored against the ledger (recall, precision, false alarms);
- referential integrity: orphans planted vs orphans found, per relationship;
- format correctness: every output file parses, and all formats agree with each other;
- reproducibility: both runs give the same fingerprint (every file's hash);
- constraint coverage: share of schema constraints that at least one planted defect tests (dataset mode).
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
import tempfile
from pathlib import Path
from typing import Any, Mapping

from . import coverage as coverage_mod
from . import scorer

REPO = Path(__file__).resolve().parents[4]


def _load(path: Path, root: Path) -> tuple[dict, dict, dict | None]:
    config = json.loads(Path(path).read_text())
    schema = json.loads((root / config["schema"]["path"]).read_text())
    drift = next((json.loads((root / d["params"]["to_schema"]).read_text())
                  for d in config.get("defects", []) if d.get("defect_id") == "SCHEMA_DRIFT"), None)
    return config, schema, drift


def make_pack(path: Path, out: Path, root: Path = REPO):
    """Run one config with the real pipeline and the validator. Returns (RunResult, config, schema)."""
    from synthforge.planner import default_stages
    from synthforge.runner import run
    from synthforge.validate import validate

    config, schema, drift = _load(path, root)
    drifts = [drift] if drift else []
    stages = default_stages(validate=lambda pack: validate(pack, schema, config, drift_schemas=drifts))
    return run(schema, config, out, stages, drift_schema=drift), config, schema


def _conformance(total: int, ledger: list, unexplained: list) -> tuple[int, int, float]:
    """(rows the ledger did not touch, rows among them with an unexplained finding, share that conform)."""
    touched = {(r["entity"], str(r["record_position"])) for r in ledger if r.get("record_position")}
    untouched = max(total - len(touched), 0)
    bad = len({(f.get("entity"), str(f.get("record_position") or f.get("record_ref"))) for f in unexplained})
    return untouched, bad, round((untouched - bad) / untouched, 4) if untouched else 1.0


def _ri(report: Mapping, ledger: list) -> list[dict]:
    planted: dict[str, int] = {}
    for row in ledger:
        if row.get("expected_check") == "referential_integrity":
            planted[row["entity"]] = planted.get(row["entity"], 0) + 1
    out = []
    for rel in report.get("referential_integrity", []):
        out.append({"relationship": rel["relationship_id"], "child": rel["child"],
                    "planted": planted.get(rel["child"], 0), "found": rel["violations_found"]})
    # one child with two relationships: compare the totals per child
    for item in out:
        same = [o for o in out if o["child"] == item["child"]]
        item["match"] = sum(o["found"] for o in same) == item["planted"]
    return out


def evaluate_config(path: Path, work: Path, root: Path = REPO) -> dict:
    first, config, schema = make_pack(path, work / "a", root)
    second, _, _ = make_pack(path, work / "b", root)
    out = first.pack_root / "output"
    report = json.loads((out / "quality_report.json").read_text())
    ledger = list(csv.DictReader(open(out / "anomaly_ledger.csv", encoding="utf-8")))
    summary = report["summary"]

    total = summary["total_records"]
    untouched, unexplained, conformance = _conformance(total, ledger, report.get("unexplained_findings", []))

    measured = {m["entity"]: m["validity_rate"] for m in report.get("quality_mix", [])}
    expected = first.manifest.get("expected_quality", {}).get("validity_rate", {})
    rules = [{"id": a["id"], "defect_id": a["defect_id"], "requested": a.get("requested_rows"),
              "actual": a.get("actual_rows")} for a in first.manifest.get("applied_rules", [])]

    accuracy = scorer.score(ledger, report.get("findings", []))
    batch_rows = [r for r in ledger if not r.get("record_position") and r.get("expected_check") not in ("", "none")]

    outputs = report.get("outputs", [])
    mode = config.get("mode", "dataset")
    result = {
        "config": str(Path(path).name), "config_id": config.get("config_id"), "mode": mode,
        "seed": config.get("seed"), "records": total, "ledger_rows": len(ledger),
        "validator": {"status": summary["status"], "missed": summary["missed_defects"],
                      "unexplained": summary["unexplained_findings"]},
        "schema_conformance": {"untouched_rows": untouched, "unexplained_findings": unexplained,
                               "rate": conformance},
        "quality_mix": {"rules": rules, "rules_short": [r["id"] for r in rules if r["actual"] != r["requested"]],
                        "expected_validity": expected, "measured_validity": measured,
                        "validity_match": all(abs(expected.get(k, 1.0) - v) < 1e-4 for k, v in measured.items())},
        "anomaly_accuracy": {k: accuracy[k] for k in ("planted", "caught", "missed", "recall", "precision",
                                                      "false_alarms")}
                            | {"wrong_check_name": len(accuracy["wrong_check_name"]),
                               "batch_level_defects": len(batch_rows)},
        "referential_integrity": _ri(report, ledger),
        "formats": {"files": len(outputs), "parsed_ok": sum(bool(o.get("parsed_ok")) for o in outputs),
                    "formats": sorted({o["format"] for o in outputs}), "problems": report.get("problems", [])},
        "reproducible": first.manifest["fingerprint"] == second.manifest["fingerprint"],
        "fingerprint": first.manifest["fingerprint"],
    }
    if mode == "dataset":
        cov = coverage_mod.coverage(schema, ledger)
        result["coverage"] = {k: cov[k] for k in ("constraints", "tested", "coverage_pct", "by_check")}
    return result


def evaluate(paths: list[Path], root: Path = REPO) -> list[dict]:
    with tempfile.TemporaryDirectory(prefix="synthforge_eval_") as tmp:
        return [evaluate_config(p, Path(tmp) / f"c{i}", root) for i, p in enumerate(paths)]


def passed(result: Mapping) -> bool:
    return (result["validator"]["status"] == "PASS" and result["schema_conformance"]["rate"] == 1.0
            and not result["quality_mix"]["rules_short"] and result["quality_mix"]["validity_match"]
            and result["anomaly_accuracy"]["recall"] == 1.0 and result["anomaly_accuracy"]["precision"] == 1.0
            and result["anomaly_accuracy"]["wrong_check_name"] == 0
            and all(r["match"] for r in result["referential_integrity"])
            and result["formats"]["parsed_ok"] == result["formats"]["files"] and not result["formats"]["problems"]
            and result["reproducible"])


def _pct(x: float) -> str:
    return f"{100 * x:.1f}%"


def to_markdown(results: list[dict]) -> str:
    lines = ["# SynthForge evaluation", "",
             "Made by `python -m synthforge.report.evaluate` (or `python scripts/evaluate.py`). Every config is "
             "run twice with its seed through the real pipeline (generator, defect engine, writers, validator). "
             "All schemas and data are Team T38's own and fictional.", "",
             "| Config | Mode | Records | Planted | Validator | Conformance | Recall | Precision | Quality mix | "
             "Ref. integrity | Formats | Reproducible | Coverage | Result |",
             "|---|---|---:|---:|---|---:|---:|---:|---|---|---|---|---:|---|"]
    for r in results:
        a, q, f = r["anomaly_accuracy"], r["quality_mix"], r["formats"]
        ri = r["referential_integrity"]
        lines.append(" | ".join([
            f"| `{r['config']}`", r["mode"], str(r["records"]), str(r["ledger_rows"]),
            f"{r['validator']['status']} ({r['validator']['missed']} missed, {r['validator']['unexplained']} unexplained)",
            _pct(r["schema_conformance"]["rate"]), _pct(a["recall"]), _pct(a["precision"]),
            "as asked" if not q["rules_short"] and q["validity_match"] else "differs",
            ("n/a" if not ri else ("all match" if all(x["match"] for x in ri) else "differs")),
            f"{f['parsed_ok']}/{f['files']} parse, {', '.join(f['formats'])}",
            "yes" if r["reproducible"] else "NO",
            f"{r['coverage']['coverage_pct']}%" if "coverage" in r else "n/a",
            "PASS" if passed(r) else "FAIL"]) + " |")
    lines += ["", "## What each column means", "",
              "- **Conformance**: rows the ledger did not touch that pass every schema check and rule.",
              "- **Recall / Precision**: every validator finding scored against the ledger by the check scorer "
              "(`synthforge.report.scorer`), batch-level pipeline defects (missing batch, spike, gap, drift) "
              "included, matched by checkpoint id.",
              "- **Quality mix**: every defect rule made as many rows as it asked for, and the manifest's expected "
              "validity rate per entity equals what the validator measured.",
              "- **Ref. integrity**: orphan rows planted vs orphan rows found, per child table.",
              "- **Formats**: every file re-read by the validator; formats compared with each other.",
              "- **Reproducible**: two runs give the same fingerprint (SHA-256 of every file).",
              "- **Coverage**: schema constraints (types, enums, patterns, lengths, ranges, keys, relationships, "
              "rules) that at least one planted defect tests. Dataset mode only.", ""]
    for r in results:
        lines += [f"## `{r['config']}` ({r['config_id']})", "",
                  f"Seed {r['seed']}, fingerprint `{r['fingerprint'][:16]}…`.", "",
                  "| Entity | Expected validity | Measured |", "|---|---:|---:|"]
        for entity, value in r["quality_mix"]["measured_validity"].items():
            lines.append(f"| {entity} | {_pct(r['quality_mix']['expected_validity'].get(entity, 1.0))} | {_pct(value)} |")
        a = r["anomaly_accuracy"]
        lines += ["", f"Planted row defects {a['planted']}, caught {a['caught']}, false alarms {a['false_alarms']}, "
                      f"wrong check name {a['wrong_check_name']}, batch-level defects {a['batch_level_defects']}."]
        if r["referential_integrity"]:
            lines += ["", "| Relationship | Child | Planted | Found |", "|---|---|---:|---:|"]
            lines += [f"| {x['relationship']} | {x['child']} | {x['planted']} | {x['found']} |"
                      for x in r["referential_integrity"]]
        if "coverage" in r:
            c = r["coverage"]
            lines += ["", f"Constraint coverage {c['tested']}/{c['constraints']} ({c['coverage_pct']}%): "
                      + ", ".join(f"{k} {v['tested']}/{v['constraints']}" for k, v in c["by_check"].items()) + "."]
        lines.append("")
    return "\n".join(lines)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("configs", nargs="*", type=Path)
    parser.add_argument("--root", type=Path, default=REPO, help="folder schema paths are relative to")
    parser.add_argument("--md", type=Path, help="write the Markdown report here")
    parser.add_argument("--json", type=Path, help="write the JSON results here")
    args = parser.parse_args(argv)
    paths = args.configs or sorted((args.root / "samples" / "configs").glob("*.json"))
    results = evaluate(paths, args.root)
    text = to_markdown(results)
    if args.md:
        args.md.write_text(text + "\n", encoding="utf-8")
    if args.json:
        args.json.write_text(json.dumps(results, indent=2, default=str) + "\n", encoding="utf-8")
    if not args.md:
        print(text)
    return 0 if all(passed(r) for r in results) else 1


if __name__ == "__main__":
    sys.exit(main())

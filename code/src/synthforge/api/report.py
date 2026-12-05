"""The quality report as the UI reads it: the validator's report plus the "expected" columns of the organisers' format.

The validator writes what it found; the organisers' report also says what was asked for (requested volume, requested
rows per defect, violations expected). Those come from the config and the ledger and are added here, without
changing the file in the pack.
"""

from __future__ import annotations

from collections import Counter
from typing import Any, Mapping

from .scenario import volumes

RERUN = ("Same configuration file, same seed and same generator version produce byte-identical output files. "
         "Compare the sha256 values in manifest.json.")
FLAGS = {"outlier", "distribution_drift", "volume_profile", "timestamp_continuity"}
RELATION_DEFECTS = {"BROKEN_FOREIGN_KEY", "ORPHAN_RECORD"}
ADDS_ROWS = {"DUPLICATE_RECORD", "DUPLICATE_KEY"}
BATCH_DETAIL = {
    "checkpoint_continuity": "checkpoint {ref} is missing from the checkpoint log",
    "volume_profile": "{value} records in this batch, far above the typical batch",
    "distribution_drift": "the batch mean of {field} is {value}, far from the typical batch",
    "timestamp_continuity": "a gap of {value} between events in this batch"}


def ui_report(report: Mapping, config: Mapping, schema: Mapping, ledger: list[Mapping], manifest: Mapping) -> dict[str, Any]:
    out = dict(report)
    requested = volumes(schema, config)
    added = Counter(l["entity"] for l in ledger if l.get("defect_id") in ADDS_ROWS)  # a planted duplicate is one more row
    dataset = config.get("mode", "dataset") == "dataset"
    out["volume"] = [{"requested": (requested.get(v["entity"], v.get("generated")) + added.get(v["entity"], 0)) if dataset
                      else v.get("generated"), **v} for v in report.get("volume", [])]

    asked = {r.get("defect_id"): r.get("requested_rows") for r in (manifest.get("applied_rules") or []) if isinstance(r, Mapping)}
    by_defect = Counter()
    for r in manifest.get("applied_rules") or []:
        if isinstance(r, Mapping) and r.get("requested_rows") is not None:
            by_defect[r.get("defect_id")] += r["requested_rows"]
    out["defects_by_type"] = [{"requested_rows": by_defect.get(d["defect_id"], d.get("injected_rows", 0)), **d}
                              for d in report.get("defects_by_type", [])]
    del asked
    # Rules the validator has no row for (boundary rows are valid and expect nothing) and rules that could place fewer
    # rows than asked (or none) still show, so requested versus planted is never hidden.
    planted, kinds = Counter(), {}
    for r in manifest.get("applied_rules") or []:
        if isinstance(r, Mapping) and r.get("actual_rows") is not None:
            planted[r.get("defect_id")] += r["actual_rows"]
            kinds[r.get("defect_id")] = r.get("class")
    listed = {d["defect_id"] for d in out["defects_by_type"]}
    for defect, rows in sorted(by_defect.items()):
        if rows > 0 and defect not in listed:
            n = planted.get(defect, 0)
            valid = kinds.get(defect) == "boundary_valid"   # a boundary row must pass: nothing to catch
            out["defects_by_type"].append({"defect_id": defect, "requested_rows": rows, "injected_rows": n,
                                           "detected_rows": n if valid else 0})
    why: dict[str, str] = {}   # the engine's reason when a rule placed fewer rows than asked
    for r in manifest.get("applied_rules") or []:
        if isinstance(r, Mapping) and r.get("reason"):
            why.setdefault(r.get("defect_id"), f"{r.get('id')}: {r['reason']}")
    out["defects_by_type"] = [{**d, "reason": why[d["defect_id"]]} if d["defect_id"] in why else d
                              for d in out["defects_by_type"]]
    out["checks"] = [{"class": "anomaly_flag" if c["check"] in FLAGS else "failure", **c} for c in report.get("checks", [])]

    relations = {r["relationship_id"]: r for r in schema.get("relationships", [])}
    broken = Counter(l["entity"] for l in ledger if l.get("defect_id") in RELATION_DEFECTS)
    out["referential_integrity"] = [
        {"cardinality": relations.get(r["relationship_id"], {}).get("cardinality", ""),
         "violations_expected": broken.get(r.get("child"), 0) if r.get("violations_found") else 0, **r}
        for r in report.get("referential_integrity", [])]

    per_rule = Counter(str(l.get("expected_check", "")).split(":", 1)[1] for l in ledger
                       if str(l.get("expected_check", "")).startswith("rule:"))
    out["rule_conformance"] = [{"violations_expected": per_rule.get(r["rule_id"], 0), **r}
                               for r in report.get("rule_conformance", [])]
    batch = [{"check": f["check"], "ref": f["record_ref"], "class": "flag" if f.get("flag") else "fail",
              "detail": BATCH_DETAIL[f["check"]].format(ref=f["record_ref"], value=f.get("value"), field=f.get("field"))}
             for f in report.get("findings", []) if f.get("check") in BATCH_DETAIL]
    if batch:
        out["batch_findings"] = batch
    out.setdefault("reproducibility", {"seed": report.get("seed", config.get("seed")), "rerun_rule": RERUN})
    return out

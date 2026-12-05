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


def ui_report(report: Mapping, config: Mapping, schema: Mapping, ledger: list[Mapping], manifest: Mapping) -> dict[str, Any]:
    out = dict(report)
    requested = volumes(schema, config)
    out["volume"] = [{"requested": requested.get(v["entity"], v.get("generated")), **v} for v in report.get("volume", [])]

    asked = {r.get("defect_id"): r.get("requested_rows") for r in (manifest.get("applied_rules") or []) if isinstance(r, Mapping)}
    by_defect = Counter()
    for r in manifest.get("applied_rules") or []:
        if isinstance(r, Mapping) and r.get("requested_rows") is not None:
            by_defect[r.get("defect_id")] += r["requested_rows"]
    out["defects_by_type"] = [{"requested_rows": by_defect.get(d["defect_id"], d.get("injected_rows", 0)), **d}
                              for d in report.get("defects_by_type", [])]
    del asked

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
    out.setdefault("reproducibility", {"seed": report.get("seed", config.get("seed")), "rerun_rule": RERUN})
    return out

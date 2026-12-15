"""Clean and defect previews for the UI: a small run of the real generator and defect engine, shown as tables.

Dataset mode previews at most ``CAP`` rows per entity (the percentages still apply, so counts are scaled down);
API and pipeline previews run the whole plan, which is small.
"""

from __future__ import annotations

from typing import Any, Mapping

from synthforge.defects.planner.precedence import budget as class_budget
from synthforge.planner import make_api_plan, make_pipeline_plan, make_plan

from .samples import load_drift_schema
from .scenario import main_entity, volumes
from .tables import build_table, counts, finding, flat

CAP = 200
NOTE = "A preview runs the real generator and defect engine on a sample; the full run uses your volumes."


def _pk(schema: Mapping, entity: str) -> list[str]:
    return next((e.get("primary_key") or [] for e in schema["entities"] if e["name"] == entity), [])


def _order(schema: Mapping) -> list[str]:
    return [e["name"] for e in schema["entities"]]


def _small(schema: Mapping, config: Mapping) -> tuple[dict, list[str]]:
    cfg, notes = dict(config), [NOTE]
    if cfg.get("mode", "dataset") == "dataset":
        full = volumes(schema, cfg)
        raw = dict(cfg.get("volume") or {})
        # sizes given as a number are capped; sizes that follow a parent (per_parent ...) shrink with their parent
        cfg["volume"] = {e: (min(v, CAP) if isinstance(v, int) else v) for e, v in raw.items()}
        if any(isinstance(raw.get(e), int) and n > CAP for e, n in full.items()):
            notes.append(f"Preview size: at most {CAP} rows per entity, so percentages give fewer rows than the full run.")
    return cfg, notes


def _has_flags(table: Mapping) -> bool:
    """A defect preview lists an entity only if something was planted in it; its table still carries the
    first rows as well as the flagged ones, so the UI can show flagged rows in context ("All rows")."""
    return any(r["flags"] or r["rowFlags"] for r in table["rows"])

def _dataset(schema, config, defects: bool):
    cfg, notes = _small(schema, config)
    plan = make_plan(schema, cfg)
    tables, found = [], []
    for name in _order(schema):
        rows = plan.rows[name] if defects else plan.clean_rows[name]
        table, loose = build_table(name, rows, plan.ledger if defects else [], _pk(schema, name), only_flagged=False)
        if not defects or _has_flags(table):
            tables.append(table)
        found += loose
    if defects:
        notes += [f"Rule {s['rule_id']} ({s['defect_id']}): asked for {s['requested']}, can place {s['actual']} ({s['reason']})." for s in plan.shortfalls]
    budget = _budget(plan) if defects else None
    for b in budget or []:
        if b["planned"] < b["requested"]:
            notes.append(f"Quality mix: {b['entity']}: {b['requested']} {b['class']} row(s) requested, {b['planned']} planned. {b['reason']}")
    return tables, found, plan.ledger, notes, budget


def _budget(plan) -> list[dict]:
    """Requested versus planned versus injected rows per entity and class, from the engine's own allocation summary.

    Additive information for the UI: nothing in the plan changes. A percentage the plan could not spend (no rule of
    that class targets the entity) is reported here instead of disappearing."""
    rules = {(r["entity"], r["class"]) for r in plan.report["applied_rules"] if not r["how"].startswith("batch")}
    out = []
    for m in plan.report["quality_mix"]:
        for cls, key, done in (("bad", "bad", "bad_rows"), ("anomaly", "anomaly", "anomaly_rows"), ("boundary_valid", "boundary", "boundary_rows")):
            requested = class_budget(m["base_rows"], m[f"requested_{key}_pct"])
            planned = m[f"allocated_{key}_rows"]
            if not requested and not planned:
                continue
            reason = ""
            if planned < requested:
                reason = (f"No {cls} defect rule targets {m['entity']}, so the {m[f'requested_{key}_pct']}% was not spent. "
                          "Add a rule for it, or no defect of that class fits any of its fields.") if (m["entity"], cls) not in rules else                          "The rules on this entity plan fewer rows than the percentage asks for."
            out.append({"entity": m["entity"], "class": cls, "requested": requested, "planned": planned, "injected": m[done], "reason": reason})
    return out


def _api(schema, config, defects: bool):
    result = make_api_plan(schema, config)
    ledger = [e.as_record() for e in result.ledger]
    cases = result.cases if defects else [c for c in result.cases if c["case_id"] not in {l["record_ref"] for l in ledger}
                                          and c.get("expected_status") in (200, 201, 207, None)]
    tables, found = [], []
    for entity in dict.fromkeys(c["entity"] for c in cases):
        mine = [c for c in cases if c["entity"] == entity]
        rows = [c["body"] if isinstance(c["body"], Mapping) else {"body": str(c["body"])} for c in mine]
        extra = [{"case_id": c["case_id"], "expected_status": str(c.get("expected_status", ""))} for c in mine]
        table, loose = build_table(entity, rows, ledger if defects else [], ["case_id"], only_flagged=False, extra=extra)
        for r in table["rows"]:
            r["position"] = r["position"]
        if not defects or _has_flags(table):
            tables.append(table)
        found += loose
    return tables, found, ledger, [NOTE, "API mode: each invalid request carries exactly one defect and an expected status."]


def _pipeline(schema, config, defects: bool):
    result = make_pipeline_plan(schema, config, load_drift_schema(config))
    ledger = [e.as_record() for e in result.ledger]
    flagged = {l["record_ref"] for l in ledger}
    entity = main_entity(schema, config)
    key = next((e.get("stream", {}).get("event_key") for e in schema["entities"] if e["name"] == entity), None)
    rows, extra = [], []
    for rel, batch in result.partitions.items():
        for event in batch:
            if not defects and key and event.get(key) in flagged:
                continue
            rows.append(event)
            extra.append({"batch": rel.split("/")[-2] if "/" in rel else rel})
    table, loose = build_table(entity, rows, ledger if defects else [], [key] if key else [], only_flagged=False,
                               extra=extra)
    return [table] if (not defects or _has_flags(table)) else [], loose, ledger, [
        NOTE, "Pipeline mode: batch-level defects (a missing batch, a volume spike) have no row, so they are listed as findings."]


def _preview(schema: Mapping, config: Mapping, defects: bool) -> dict:
    mode = config.get("mode", "dataset")
    result = {"api": _api, "pipeline": _pipeline}.get(mode, _dataset)(schema, config, defects)
    tables, loose, ledger, notes = result[:4]
    if not defects:
        return {"tables": tables, "notes": notes}
    out = {"tables": tables, "findings": [finding(e) for e in loose], "counts": counts(ledger), "notes": notes}
    if len(result) > 4 and result[4] is not None:
        out["budget"] = result[4]
    return out


def clean_preview(schema: Mapping, config: Mapping) -> dict:
    return _preview(schema, config, False)


def defect_preview(schema: Mapping, config: Mapping) -> dict:
    return _preview(schema, config, True)

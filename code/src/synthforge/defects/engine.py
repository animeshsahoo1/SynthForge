"""Entry points: make_plan(...) then inject(...). Input rows are never modified."""
import copy
from collections import Counter
from dataclasses import dataclass

from . import apply
from .defects import api, get, record, registered, relationship, rule, value  # noqa: F401  (subpackages register)
from .defects.base import Context
from .ledger.positions import finalise, retag
from .planner import autotarget, inputs, pairs
from .planner.profile import clean as clean_profile
from .planner.allocate import Shortfall, allocate
from .planner.select import Plan, select


@dataclass
class Result:
    rows: dict
    ledger: list
    report: dict


def _context(schema, config, catalog, rows) -> Context:
    data = {e.name: copy.deepcopy(rows.get(e.name, [])) for e in schema.entities}
    return Context(schema, config, catalog, data, {k: list(v) for k, v in data.items()})


def _eligible(ctx, planned, row) -> bool:
    return get(planned.defect_id).is_eligible(ctx, planned, row)


def _claim(ctx, planned) -> None:
    get(planned.defect_id).claim(ctx, planned)


def make_plan(schema, config, catalog: dict, rows: dict, profile: dict) -> Plan:
    """Decide counts and target rows. `rows` are the clean rows per entity."""
    profile = clean_profile(profile)
    ctx = _context(schema, config, catalog, rows)
    extra, paired = [], ()
    if autotarget.needed(config):
        how = pairs.mode(config, profile)
        if how == "off":
            config, extra = autotarget.expand(ctx, profile)
        else:
            config, extra, paired = pairs.expand(ctx, profile, how)
        ctx.config = config
    chosen, tried = None, inputs.mode(config)
    if tried != "off":
        config, missed, chosen = inputs.expand(ctx, config, profile, tried)
        ctx.config, extra = config, extra + missed
    allocation = allocate(schema, config, profile, catalog, ctx.rows)
    allocation.shortfalls += extra
    unsupported = [a for a in allocation.allocations
                   if a.how.startswith("batch") or a.defect_id not in registered()]
    for a in unsupported:
        allocation.shortfalls.append(Shortfall(a.id, a.defect_id, a.requested_rows, 0,
                                               "batch defects need pipeline mode (not built yet)"
                                               if a.how.startswith("batch") else "no implementation yet"))
    usable = copy.copy(allocation)
    usable.allocations = [a for a in allocation.allocations if a not in unsupported]
    plan = select(ctx, usable, _eligible, _claim)
    plan.allocation, plan.config, plan.pairs, plan.inputs = allocation, config, paired, chosen
    return plan


def inject(schema, config, catalog: dict, rows: dict, plan: Plan, pack_id: str | None = None) -> Result:
    config = plan.config or config
    ctx = _context(schema, config, catalog, rows)
    entries = apply.run(ctx, plan.planned)
    ledger = finalise(entries, ctx.rows, schema, config, pack_id or config.config_id)
    pairs.link(plan.pairs, ledger)
    report = _report(ctx, plan, ledger)
    if plan.pairs:
        report["pairs"] = pairs.table(plan.pairs, ledger)
    if plan.inputs is not None:
        inputs.link(plan.inputs, ledger)
        report["bad_inputs"] = inputs.table(plan.inputs, ledger)
    retag(ctx.rows)
    return Result(ctx.rows, ledger, report)


def _report(ctx, plan, ledger) -> dict:
    """Requested against actual: input for the manifest (person 3) and quality report (person 4)."""
    rules_out = []
    for a in plan.allocation.allocations:
        mine = [e for e in ledger if e.config_rule_id == a.id and e.expected_check != "none"]
        if a.case_class == "boundary_valid":
            mine = [e for e in ledger if e.config_rule_id == a.id]
        rules_out.append({"id": a.id, "defect_id": a.defect_id, "entity": a.entity, "class": a.case_class,
                          "requested_rows": a.requested_rows, "actual_rows": len(mine), "how": a.how})
    entities = []
    for mix in plan.allocation.quality_mix:
        name = mix["entity"]
        marked = {c: {id(e.row) for e in ledger if e.entity == name and e.case_class == c and e.row is not None}
                  for c in ("bad", "anomaly", "boundary_valid")}
        total = len(ctx.rows[name])
        entities.append({**mix, "records": total, "bad_rows": len(marked["bad"]),
                         "anomaly_rows": len(marked["anomaly"]), "boundary_rows": len(marked["boundary_valid"]),
                         "valid_records": total - len(marked["bad"])})
    checks = Counter((e.entity, e.expected_check) for e in ledger if e.expected_check != "none")
    return {
        "record_counts": {name: len(r) for name, r in ctx.rows.items()},
        "applied_rules": rules_out,
        "quality_mix": entities,
        "expected_failures_by_check": [{"entity": e, "check": c, "count": n} for (e, c), n in sorted(checks.items())],
        "shortfalls": [{"rule_id": s.rule_id, "defect_id": s.defect_id, "requested": s.requested,
                        "actual": s.actual, "reason": s.reason} for s in plan.shortfalls],
    }

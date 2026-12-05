"""Picks the rows for every allocation: record positions first, then explicit rules, then weighted ones."""
from dataclasses import dataclass

from ..defects.base import Planned
from .allocate import Shortfall
from .eligibility import reason_never
from .locks import Locks


@dataclass
class Plan:
    planned: list
    allocation: object  # AllocationResult
    shortfalls: list
    config: object = None  # the config actually planned (auto-targeted rules included)
    pairs: tuple = ()  # boundary pairs, when planned as pairs
    inputs: list | None = None  # (rule id, style) of the form-style inputs; None when not asked for


def _planned(allocation, index=None, sequence=0) -> Planned:
    rule = allocation.rule
    target = rule.target
    field = target.get("field")
    return Planned(rule.id, rule.defect_id, allocation.entity, index=index, field=field, params=dict(rule.params),
                   rule=target.get("rule") or rule.params.get("rule"), relationship=target.get("relationship"),
                   side=rule.params.get("side"), sequence=sequence)


def _priority(allocation) -> int:
    if allocation.how == "record_positions":
        return 0
    if not allocation.how.startswith("weight"):
        return 1 if allocation.how != "boundary case" else 2
    return 3 if allocation.case_class != "bad" else 4


def select(ctx, allocation_result, eligible, claim=None) -> Plan:
    """eligible(ctx, planned, row) -> bool decides whether a row can take the planned defect."""
    schema, config = ctx.schema, ctx.config
    locks = Locks(schema, ctx.originals)
    chosen, shortfalls = [], list(allocation_result.shortfalls)
    removed = set()
    for a in allocation_result.allocations:
        if a.defect_id != "ORPHAN_RECORD":
            continue
        rel = schema.relationship(a.rule.target["relationship"])
        for n, parent in enumerate(a.parents):
            p = _planned(a, parent, n)
            p.entity = rel.parent
            chosen.append(p)
            removed.add((rel.parent, parent))
            locks.used.add((rel.parent, parent))
            key = tuple(ctx.originals[rel.parent][parent].get(k) for k in rel.parent_key)
            locks.used.update((rel.child, i) for i, r in enumerate(ctx.originals[rel.child])
                              if tuple(r.get(k) for k in rel.child_key) == key)

    pending = [a for a in allocation_result.allocations
               if a.defect_id != "ORPHAN_RECORD" and not a.how.startswith("batch")]
    for a in sorted(pending, key=_priority):  # stable: config order within a priority
        if a.requested_rows == 0:
            continue
        template = _planned(a)
        never = reason_never(schema, config, template)
        if never:
            shortfalls.append(Shortfall(a.id, a.defect_id, a.requested_rows, 0, never))
            continue
        rows = ctx.originals[a.entity]
        if a.how == "record_positions":
            survivors = [i for i in range(len(rows)) if (a.entity, i) not in removed]
            order = [survivors[p - 1] for p in a.rule.record_positions if 0 < p <= len(survivors)]
        else:
            order = list(range(len(rows)))
            ctx.rng("select", a.id).shuffle(order)
        picked = 0
        for index in order:
            if picked == a.requested_rows:
                break
            candidate = _planned(a, index, picked)
            if locks.free(candidate, index) and eligible(ctx, candidate, rows[index]):
                locks.take(candidate, index)
                if claim:
                    claim(ctx, candidate)
                chosen.append(candidate)
                picked += 1
        if picked < a.requested_rows:
            shortfalls.append(Shortfall(a.id, a.defect_id, a.requested_rows, picked, "not enough eligible free rows"))
    return Plan(chosen, allocation_result, shortfalls)

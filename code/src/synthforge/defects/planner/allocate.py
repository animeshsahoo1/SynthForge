"""Turns defect rules and percentages into row counts.

Explicit rules (count, percentage, record_positions) are always honoured and come first. Weighted rules share
what is left of the budget by largest remainder; ties go to the rule that comes first in the config.
"""
from dataclasses import dataclass, field
from fractions import Fraction

from ..adapters.rng import stream
from .eligibility import summed_child_keys
from .precedence import budget, resolve, round_half_up, scoped

BATCH_DEFECTS = {"MISSING_BATCH", "VOLUME_SPIKE", "TIMESTAMP_GAP", "DISTRIBUTION_SHIFT", "SCHEMA_DRIFT"}
CLASSES = ("bad", "anomaly", "boundary_valid")


@dataclass
class Allocation:
    rule: object  # DefectRule
    entity: str
    case_class: str
    requested_rows: int
    how: str
    parents: list = field(default_factory=list)  # orphan rules: indices of parent rows to remove

    @property
    def id(self):
        return self.rule.id

    @property
    def defect_id(self):
        return self.rule.defect_id


@dataclass
class Shortfall:
    rule_id: str
    defect_id: str
    requested: int
    actual: int
    reason: str


@dataclass
class AllocationResult:
    allocations: list
    quality_mix: list
    shortfalls: list

    def by_id(self, rule_id):
        return next(a for a in self.allocations if a.id == rule_id)


def entity_of(rule, schema) -> str:
    target = rule.target
    if "entity" in target:
        return target["entity"]
    if "relationship" in target:
        return schema.relationship(target["relationship"]).child
    if len(schema.entities) == 1:
        return schema.entities[0].name
    raise ValueError(f"defect rule {rule.id}: target names no entity")


def share(total: int, weights: list) -> list:
    """Largest-remainder split of total over weights; ties favour the earlier entry."""
    whole = sum((Fraction(str(w)) for w in weights), Fraction(0))
    if total <= 0 or whole <= 0:
        return [0] * len(weights)
    exact = [total * Fraction(str(w)) / whole for w in weights]
    counts = [int(e) for e in exact]
    order = sorted(range(len(weights)), key=lambda i: (-(exact[i] - counts[i]), i))
    for i in order[: total - sum(counts)]:
        counts[i] += 1
    return counts


class _Orphans:
    """Chooses parents to remove. A parent qualifies if it has children in the target relationship only."""

    def __init__(self, schema, rows, seed, reserved):
        self.schema, self.rows, self.seed, self.reserved = schema, rows, seed, reserved
        self.taken = set()  # (entity, index)

    def candidates(self, rule):
        rel = self.schema.relationship(rule.target["relationship"])
        if summed_child_keys(self.schema, rel.parent):  # removing it would also break its own parent's total
            return rel, [], {}
        children = {}
        for i, row in enumerate(self.rows[rel.child]):
            children.setdefault(tuple(row.get(k) for k in rel.child_key), []).append(i)
        busy = set()
        for other in self.schema.relationships:
            if other.parent == rel.parent and other.relationship_id != rel.relationship_id:
                used = {tuple(r.get(k) for k in other.child_key) for r in self.rows[other.child]}
                busy |= {i for i, r in enumerate(self.rows[rel.parent])
                         if tuple(r.get(k) for k in other.parent_key) in used}
        found = {}
        for i, row in enumerate(self.rows[rel.parent]):
            mine = children.get(tuple(row.get(k) for k in rel.parent_key), [])
            if not mine or i in busy or (rel.parent, i) in self.taken:
                continue
            if any((rel.child, c) in self.reserved | self.taken for c in mine):
                continue
            found[i] = mine
        # Prefer a typical parent (child count nearest the average) so counts stay predictable.
        typical = round_half_up(len(self.rows[rel.child]) / max(len(self.rows[rel.parent]), 1))
        order = sorted(found)
        stream(self.seed, "defects", "orphan", rule.id).shuffle(order)
        order.sort(key=lambda i: abs(len(found[i]) - typical))
        return rel, order, found

    def take(self, rule, parents: int | None = None, child_budget: int | None = None):
        """Either a number of parents, or as many parents as fit in a budget of child rows."""
        chosen, orphaned = [], 0
        while True:
            rel, order, found = self.candidates(rule)
            if parents is not None:
                if len(chosen) >= parents or not order:
                    break
                pick = order[0]
            else:
                pick = next((i for i in order if len(found[i]) <= child_budget - orphaned), None)
                if pick is None:
                    break
            chosen.append(pick)
            orphaned += len(found[pick])
            self.taken.add((rel.parent, pick))
            self.taken.update((rel.child, c) for c in found[pick])
        return chosen, orphaned


def allocate(schema, config, profile: dict, catalog: dict, rows: dict) -> AllocationResult:
    result = AllocationResult([], [], [])
    sizes = {e.name: len(rows.get(e.name, [])) for e in schema.entities}
    reserved = set()
    for rule in config.defects:
        if rule.record_positions:
            reserved.update((entity_of(rule, schema), p - 1) for p in rule.record_positions)
    orphans = _Orphans(schema, rows, config.seed, reserved)
    explicit_used: dict = {}  # (entity, class) -> rows
    weighted: dict = {}  # (entity, class, scope) -> [(rule, pct)]

    for rule in config.defects:
        entry = catalog[rule.defect_id]
        entity = entity_of(rule, schema)
        if rule.defect_id in BATCH_DEFECTS and rule.count is None and rule.weight is None:
            # A batch condition uses no row budget.
            result.allocations.append(Allocation(rule, entity, entry.case_class, 1, f"batch target {rule.target}"))
            continue
        parents = []
        if rule.record_positions:
            rows_wanted, how = len(rule.record_positions), "record_positions"
        elif rule.count is not None or rule.percentage is not None:
            wanted = rule.count if rule.count is not None else budget(sizes[entity], rule.percentage)
            how = "count" if rule.count is not None else "percentage"
            rows_wanted = wanted
            if rule.defect_id == "ORPHAN_RECORD":
                if rule.percentage is not None:
                    parent_entity = schema.relationship(rule.target["relationship"]).parent
                    wanted = budget(sizes[parent_entity], rule.percentage)
                parents, rows_wanted = orphans.take(rule, parents=wanted)
                how = f"{how} {wanted} parent(s)"
                if len(parents) < wanted:
                    result.shortfalls.append(Shortfall(rule.id, rule.defect_id, wanted, len(parents),
                                                       "not enough parents whose removal orphans only this relationship"))
        else:
            key = scoped(config.quality_mix, entity, rule.target, entry.case_class)
            weighted.setdefault((entity, entry.case_class, key), []).append(rule)
            continue
        if key_is_shared(config, entity, rule, entry.case_class):
            explicit_used[(entity, entry.case_class)] = explicit_used.get((entity, entry.case_class), 0) + rows_wanted
        result.allocations.append(Allocation(rule, entity, entry.case_class, rows_wanted, how, parents))

    for (entity, case_class, key), rules in weighted.items():
        if key is None:
            pct, _ = resolve(config.quality_mix, profile, entity, case_class)
            remaining = max(0, budget(sizes[entity], pct) - explicit_used.get((entity, case_class), 0))
        else:
            remaining = budget(sizes[entity], key[1])
        for rule, wanted in zip(rules, share(remaining, [r.weight if r.weight is not None else 1 for r in rules])):
            weight = rule.weight if rule.weight is not None else 1
            allocation = Allocation(rule, entity, case_class, wanted, f"weight {weight:g}")
            if rule.defect_id == "ORPHAN_RECORD":
                allocation.parents, allocation.requested_rows = orphans.take(rule, child_budget=wanted)
                if allocation.requested_rows < wanted:
                    result.shortfalls.append(Shortfall(rule.id, rule.defect_id, wanted, allocation.requested_rows,
                                                       "no parent set with exactly that many children"))
            result.allocations.append(allocation)

    for case in config.boundary_cases:
        result.allocations.append(Allocation(case, entity_of(case, schema), "boundary_valid", 1, "boundary case"))

    result.quality_mix = _summary(schema, config, profile, sizes, result.allocations)
    return result


def key_is_shared(config, entity, rule, case_class) -> bool:
    """Does an explicit rule use up the entity budget? Not if a field or rule percentage owns its target."""
    return scoped(config.quality_mix, entity, rule.target, case_class) is None


def _summary(schema, config, profile, sizes, allocations) -> list:
    out = []
    for e in schema.entities:
        totals = {c: sum(a.requested_rows for a in allocations
                         if a.entity == e.name and a.case_class == c and not a.how.startswith("batch"))
                  for c in CLASSES}
        out.append({
            "entity": e.name,
            "base_rows": sizes[e.name],
            "requested_bad_pct": resolve(config.quality_mix, profile, e.name, "bad")[0],
            "requested_anomaly_pct": resolve(config.quality_mix, profile, e.name, "anomaly")[0],
            "requested_boundary_pct": resolve(config.quality_mix, profile, e.name, "boundary_valid")[0],
            "allocated_bad_rows": totals["bad"],
            "allocated_anomaly_rows": totals["anomaly"],
            "allocated_boundary_rows": totals["boundary_valid"],
        })
    return out

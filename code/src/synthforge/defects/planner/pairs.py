"""Boundary pairs: for each limit a value exactly on it (passes) and one just outside it (fails).

Used when a config names no defects and the profile asks for just-outside testing, or when the config sets
"boundary_pairs": "within_budget" (default) keeps to the boundary and bad percentages, "all" covers every limit
whatever the percentages say, "off" leaves the profile to auto-targeting.
"""
import copy

from ..adapters.config import DefectRule
from ..defects import get
from ..ledger.format import format_value
from . import coverage
from .allocate import Shortfall
from .autotarget import usable
from .precedence import budget, resolve

MODES = ("within_budget", "all", "off")


def mode(config, profile: dict) -> str:
    chosen = config.raw.get("boundary_pairs")
    if chosen is None:
        return "within_budget" if profile.get("defect_mode") == "just_outside" else "off"
    if chosen not in MODES:
        raise ValueError(f"boundary_pairs must be one of {', '.join(MODES)}, not {chosen!r}")
    return chosen


def partner(schema, case: DefectRule) -> tuple:
    """(defect id, target, params) of the failing side of a boundary case, or (None, reason)."""
    entity = schema.entity(case.target["entity"])
    name, side = case.target["field"], case.params["side"]
    f = entity.field(name)
    target = {"entity": entity.name, "field": name}
    if side in ("min", "max", "min_items", "max_items"):
        direction = "below" if side.startswith("min") else "above"
        return "OUT_OF_RANGE", target, {"mode": "just_outside", "side": direction}
    if side == "max_length":
        return "EXCESSIVE_LENGTH", target, {"extra": 1}
    if side == "min_length":
        if f.min_length == 1 and f.required:
            return "BLANK_VALUE", target, {}
        return None, ("an empty value is allowed on an optional field" if f.min_length == 1
                      else "the defect catalog has no too-short defect")
    rule = next(r for r in schema.rules if r["rule_id"] == case.params["rule"])
    target = {"entity": entity.name, "rule": rule["rule_id"]}
    if rule["type"] != "conditional_required":
        return "INCONSISTENT_FIELD_COMBINATION", target, {"just_outside": True}
    if case.params["case"] == "empty" and rule.get("otherwise") != "must_be_empty":
        return None, "the field may be empty or filled there"
    return "INCONSISTENT_FIELD_COMBINATION", target, {"case": case.params["case"]}


def _failing(ctx, case: DefectRule) -> tuple:
    """(rule for the failing side or None, reason when None)."""
    found = partner(ctx.schema, case)
    if found[0] is None:
        return None, found[1]
    defect_id, target, params = found
    rule = DefectRule("DP", defect_id, target, count=1, params=params)
    if usable(ctx, rule, target["entity"]):
        return rule, ""
    if case.params["side"] == "min_items":
        return None, "no row can take it (an empty list is an empty cell in CSV and XLSX)"
    return None, "no clean row can go just outside this limit without breaking something else"


def _within(ctx, profile: dict, entity: str, found: list) -> list:
    """The limits the entity's percentages have room for, complete pairs first."""
    size = len(ctx.originals[entity])
    left = {c: budget(size, resolve(ctx.config.quality_mix, profile, entity, c)[0])
            for c in ("boundary_valid", "bad")}
    order = list(range(len(found)))
    ctx.rng("pairs", entity).shuffle(order)
    order.sort(key=lambda i: found[i][2] is None)
    taken = set()
    for i in order:
        paired = found[i][2] is not None
        if left["boundary_valid"] > 0 and (not paired or left["bad"] > 0):
            taken.add(i)
            left["boundary_valid"] -= 1
            left["bad"] -= paired
    return [item for i, item in enumerate(found) if i in taken]


def _room(ctx, rules, entity: str, enough: int = 20) -> int:
    """Rows able to take the tighter side of a pair, counted up to `enough`."""
    fewest = enough
    for rule in filter(None, rules):
        planned = coverage.planned_for(rule, entity)
        planned.rule = rule.target.get("rule") or rule.params.get("rule")
        count = 0
        for index, row in enumerate(ctx.originals[entity]):
            planned.index = index
            count += get(rule.defect_id).is_eligible(ctx, planned, row)
            if count == fewest:
                break
        fewest = min(fewest, count)
    return fewest


def expand(ctx, profile: dict, how: str) -> tuple:
    """(config with the paired rules, shortfalls, pair list)."""
    by_entity, shortfalls, pairs = {}, [], []
    for entity, name, case, reason in coverage.reach(ctx):
        if case is None:
            shortfalls.append(coverage.unreachable(entity, name, reason))
            pairs.append({"entity": entity, "limit": name, "passes": None, "fails": None,
                          "note": f"unreachable ({reason})"})
        else:
            by_entity.setdefault(entity, []).append((name, case, *_failing(ctx, case)))
    config = copy.copy(ctx.config)
    config.boundary_cases, config.defects = [], []
    for entity, found in by_entity.items():
        chosen = found if how == "all" else _within(ctx, profile, entity, found)
        names = {item[0] for item in chosen}
        left_out = [item[0] for item in found if item[0] not in names]
        if left_out:
            shortfalls.append(Shortfall("PAIRS", "BOUNDARY_VALUE", len(found), len(chosen),
                                        f"{entity}: the percentages leave out {', '.join(left_out)}; "
                                        'set "boundary_pairs": "all" to cover every limit'))
            pairs += [{"entity": entity, "limit": name, "passes": None, "fails": None,
                       "note": "left out by the percentages"} for name in left_out]
        # The pairs with the fewest possible rows come first, so others do not take those rows.
        for name, case, failing, reason in sorted(chosen, key=lambda item: _room(ctx, item[1:3], entity)):
            number = len(config.boundary_cases) + 1
            case.id = f"BVP{number:03d}"
            config.boundary_cases.append(case)
            if failing:
                failing.id = f"DP{number:03d}"
                config.defects.append(failing)
            pairs.append({"entity": entity, "limit": name, "passes": case.id,
                          "fails": failing.id if failing else None,
                          "note": "" if failing else f"no failing side: {reason}"})
    return config, shortfalls, pairs


def link(pairs: list, ledger: list) -> None:
    """Name the limit and the other side in the notes of each paired ledger row."""
    sides = {}
    for pair in pairs:
        if pair["passes"]:
            other = f"fails with {pair['fails']}" if pair["fails"] else pair["note"]
            sides[pair["passes"]] = f"limit {pair['limit']}; {other}"
        if pair["fails"]:
            sides[pair["fails"]] = f"just outside limit {pair['limit']}; passes with {pair['passes']}"
    for entry in ledger:
        if entry.config_rule_id in sides:
            entry.notes = "; ".join(filter(None, (entry.notes, sides[entry.config_rule_id])))


def table(pairs: list, ledger: list) -> list:
    """The pairs with the values actually written, for the preview and the report."""
    rows = {e.config_rule_id: e for e in ledger}

    def side(rule_id):
        e = rows.get(rule_id)
        return e and {"rule_id": rule_id, "field": e.field, "record_ref": e.record_ref,
                      "record_position": e.record_position, "value": format_value(e.injected_value),
                      "expected_check": e.expected_check}

    return [{**p, "passes": side(p["passes"]), "fails": side(p["fails"])} for p in pairs]

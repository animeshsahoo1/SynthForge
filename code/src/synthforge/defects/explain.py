"""Counts that show the maths: how each defect rule's row count was worked out, in one sentence.

Re-derives the numbers from the allocation (it never changes them), using the same budget rule
(``round_half_up(rows x pct / 100)``), precedence (rule > field > entity > dataset > profile) and
largest-remainder split by weight as ``planner.allocate``.
"""
from decimal import Decimal

from .planner.allocate import key_is_shared
from .planner.precedence import budget, resolve, scoped

CLASS_WORD = {"bad": "bad", "anomaly": "anomaly", "boundary_valid": "boundary"}


def _pct_text(value) -> str:
    return f"{Decimal(str(value)).normalize():f}%"


def _exact(rows: int, pct) -> str:
    value = Decimal(rows) * Decimal(str(pct)) / 100
    return f"{value.normalize():f}"


def explain(allocation, schema, config, profile: dict, sizes: dict) -> list[dict]:
    """One entry per allocation: id, defect, entity, class, rows and a ``maths`` sentence."""
    out = []
    explicit: dict = {}
    for a in allocation.allocations:
        if a.how in ("count", "percentage", "record_positions") or a.how.startswith(("count ", "percentage ")):
            if key_is_shared(config, a.entity, a.rule, a.case_class):
                explicit[(a.entity, a.case_class)] = explicit.get((a.entity, a.case_class), 0) + a.requested_rows
    groups: dict = {}
    for a in allocation.allocations:
        if a.how.startswith("weight"):
            key = scoped(config.quality_mix, a.entity, a.rule.target, a.case_class)
            groups.setdefault((a.entity, a.case_class, key), []).append(a)

    for a in allocation.allocations:
        rows = sizes.get(a.entity, 0)
        word = CLASS_WORD.get(a.case_class, a.case_class)
        if a.how == "record_positions":
            maths = f"{a.requested_rows} record position(s) listed in the rule: {list(a.rule.record_positions)}"
        elif a.how.startswith("count"):
            maths = f"count {a.rule.count} given in the rule"
            if a.defect_id == "ORPHAN_RECORD":
                maths += f"; removing those parents orphans {a.requested_rows} {a.entity} row(s)"
        elif a.how.startswith("percentage"):
            pct = a.rule.percentage
            maths = (f"{_pct_text(pct)} of {rows} {a.entity} rows = {_exact(rows, pct)} -> "
                     f"{budget(rows, pct)} (round half up)")
            if a.defect_id == "ORPHAN_RECORD":
                maths += f"; removing those parents orphans {a.requested_rows} {a.entity} row(s)"
        elif a.how.startswith("weight"):
            key = scoped(config.quality_mix, a.entity, a.rule.target, a.case_class)
            members = groups[(a.entity, a.case_class, key)]
            weights = ":".join(f"{(m.rule.weight if m.rule.weight is not None else 1):g}" for m in members)
            if key is None:
                pct, level = resolve(config.quality_mix, profile, a.entity, a.case_class)
                total = budget(rows, pct)
                used = explicit.get((a.entity, a.case_class), 0)
                maths = (f"{a.entity} {word} budget: {_pct_text(pct)} ({level} level) of {rows} rows = "
                         f"{_exact(rows, pct)} -> {total} (round half up)")
                if used:
                    maths += f"; minus {used} row(s) already taken by count/percentage rules = {max(0, total - used)}"
            else:
                scope, pct = key
                total = budget(rows, pct)
                maths = (f"{scope} {word} budget: {_pct_text(pct)} of {rows} rows = {_exact(rows, pct)} -> {total} "
                         f"(round half up)")
            if len(members) > 1:
                maths += (f"; split by weight {weights} over {', '.join(m.id for m in members)} "
                          f"(largest remainder, ties to the earlier rule) -> {a.requested_rows}")
            else:
                maths += f"; one rule takes it all -> {a.requested_rows}"
        elif a.how == "boundary case":
            maths = "one boundary case listed in boundary_cases"
        else:
            maths = f"{a.how}: no row budget"
        out.append({"id": a.id, "defect_id": a.defect_id, "entity": a.entity, "class": a.case_class,
                    "requested_rows": a.requested_rows, "maths": maths})
    return out

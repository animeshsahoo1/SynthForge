import copy

from synthforge.defects.adapters.config import parse_config
from synthforge.defects.catalog import load_catalog
from synthforge.defects.defects.base import Context
from synthforge.defects.planner.allocate import allocate
from synthforge.defects.planner.eligibility import structural
from synthforge.defects.planner.select import select
from packs_util import P02, SAMPLE, clean_rows, pack_config, pack_schema, profile


def plan(config=None):
    schema, config = pack_schema(P02), config or pack_config(P02)
    catalog = load_catalog(SAMPLE / "02_generation_config" / "defect_catalog.json")
    rows = clean_rows(P02)
    ctx = Context(schema, config, catalog, rows, {k: list(v) for k, v in rows.items()})
    return ctx, select(ctx, allocate(schema, config, profile(config.profile), catalog, rows), structural)


def key(p):
    return p.rule_id, p.entity, p.index


def test_every_allocated_row_is_planned_once():
    ctx, result = plan()
    assert not result.shortfalls
    for a in result.allocation.allocations:
        count = sum(p.rule_id == a.id for p in result.planned)
        assert count == (len(a.parents) if a.defect_id == "ORPHAN_RECORD" else a.requested_rows), a.id
    targets = [(p.entity, p.index) for p in result.planned]
    assert len(targets) == len(set(targets))


def test_record_positions_are_honoured():
    _, result = plan()
    assert sorted(p.index for p in result.planned if p.rule_id == "D16") == [0, 49]


def test_sum_violation_keeps_its_lines_untouched():
    ctx, result = plan()
    order = ctx.originals["orders"][next(p.index for p in result.planned if p.rule_id == "D13")]
    lines = {i for i, r in enumerate(ctx.originals["order_items"]) if r["order_id"] == order["order_id"]}
    assert not lines & {p.index for p in result.planned if p.entity == "order_items"}


def test_same_seed_same_plan_other_seed_other_rows():
    first = [key(p) for p in plan()[1].planned]
    assert first == [key(p) for p in plan()[1].planned]
    raw = copy.deepcopy(pack_config(P02).raw)
    raw["seed"] = 7
    other = [key(p) for p in plan(parse_config(raw))[1].planned]
    assert len(other) == len(first) and other != first


def test_shortfall_has_a_reason():
    raw = copy.deepcopy(pack_config(P02).raw)
    raw["defects"] = [
        {"id": "X1", "defect_id": "NULL_VALUE", "target": {"entity": "orders", "field": "shipped_date"}, "count": 1},
        {"id": "X2", "defect_id": "OUT_OF_RANGE", "target": {"entity": "suppliers", "field": "country_code"}, "count": 1},
        {"id": "X3", "defect_id": "NULL_VALUE", "target": {"entity": "suppliers", "field": "supplier_name"}, "count": 9},
    ]
    shortfalls = {s.rule_id: s for s in plan(parse_config(raw))[1].shortfalls}
    assert "optional" in shortfalls["X1"].reason
    assert "does not apply" in shortfalls["X2"].reason
    assert (shortfalls["X3"].requested, shortfalls["X3"].actual) == (9, 6)

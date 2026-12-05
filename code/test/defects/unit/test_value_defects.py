import pytest

from synthforge.defects import defects
from synthforge.defects.defects import value as _value  # noqa: F401  (registers)
from synthforge.defects.defects.base import Planned
from helpers import context
from oracle import findings, outliers
from packs_util import P02, P05, pack_config

CASES = [
    (P02, "NULL_VALUE", "customers", "full_name", {}, "required"),
    (P02, "BLANK_VALUE", "loyalty_accounts", "tier", {}, "required"),
    (P02, "INVALID_TYPE", "customers", "email", {}, "type"),
    (P02, "INVALID_TYPE", "order_items", "quantity", {}, "type"),
    (P02, "INVALID_TYPE", "products", "unit_price", {}, "type"),
    (P02, "INVALID_TYPE", "customers", "is_active", {}, "type"),
    (P02, "MALFORMED_DATE", "orders", "order_date", {}, "type"),
    (P02, "OUT_OF_RANGE", "products", "unit_price", {"mode": "far", "side": "above"}, "range"),
    (P02, "OUT_OF_RANGE", "order_items", "quantity", {"mode": "far"}, "range"),
    (P02, "OUT_OF_RANGE", "orders", "order_date", {"mode": "just_outside"}, "range"),
    (P02, "EXCESSIVE_LENGTH", "products", "product_name", {"extra": 15}, "length"),
    (P02, "ILLEGAL_CHARACTERS", "customers", "full_name", {}, "pattern"),
    (P02, "INVALID_ENUM", "orders", "status", {"value": "ON_HOLD"}, "enum"),
    (P05, "OUT_OF_RANGE", "registrations", "sessions", {"mode": "just_outside", "side": "above"}, "array_size"),
    (P05, "INVALID_ENUM", "registrations", "sessions", {}, "enum"),
    (P05, "INVALID_ENUM", "registrations", "attendee_type", {"value": "Student"}, "enum"),
    (P05, "EXCESSIVE_LENGTH", "registrations", "comments", {"extra": 1}, "length"),
]


def first_eligible(ctx, planned):
    defect = defects.get(planned.defect_id)
    for index, row in enumerate(ctx.originals[planned.entity]):
        planned.index = index
        if defect.is_eligible(ctx, planned, row):
            return defect
    raise AssertionError(f"no eligible row for {planned}")


@pytest.mark.parametrize("pack,defect_id,entity,field,params,check", CASES)
def test_each_bad_value_defect_fails_only_its_check(pack, defect_id, entity, field, params, check):
    ctx = context(pack)
    assert findings(ctx.schema, ctx.rows) == []
    planned = Planned("T", defect_id, entity, field=field, params=params)
    entry, = first_eligible(ctx, planned).apply(ctx, planned)
    assert entry.expected_check == check
    assert findings(ctx.schema, ctx.rows) == [(entity, planned.index, check)]
    assert entry.original_value != entry.injected_value


def test_missing_field_removes_the_key_but_not_for_csv():
    ctx = context(P02, outputs={"formats": ["jsonl"]})
    planned = Planned("T", "MISSING_FIELD", "customers", field="full_name")
    entry, = first_eligible(ctx, planned).apply(ctx, planned)
    assert "full_name" not in ctx.row(planned) and entry.injected_value == "<absent>"
    assert findings(ctx.schema, ctx.rows) == [("customers", planned.index, "required")]


def test_outlier_is_flagged_and_stays_in_range():
    ctx = context(P02)
    planned = Planned("A01", "VALUE_OUTLIER", "order_items", field="quantity", params={"min": 18, "max": 20})
    entry, = first_eligible(ctx, planned).apply(ctx, planned)
    assert 18 <= int(entry.injected_value) <= 20
    assert planned.index in outliers(ctx.rows, "order_items", "quantity")


def test_outlier_without_configured_range():
    ctx = context(P02)
    planned = Planned("A", "VALUE_OUTLIER", "products", field="unit_price")
    first_eligible(ctx, planned).apply(ctx, planned)
    assert planned.index in outliers(ctx.rows, "products", "unit_price")


@pytest.mark.parametrize("case", pack_config(P05).boundary_cases, ids=lambda c: c.id)
def test_p05_boundary_cases_pass_every_check(case):
    ctx = context(P05)
    planned = Planned(case.id, "BOUNDARY_VALUE", "registrations", field=case.target["field"], params=case.params,
                      rule=case.params.get("rule"), side=case.params["side"])
    entry, = first_eligible(ctx, planned).apply(ctx, planned)
    assert entry.expected_check == "none"
    assert findings(ctx.schema, ctx.rows) == []

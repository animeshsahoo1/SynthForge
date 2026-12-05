"""Rules inside valid data (R01 to R04) on the P02 retail_orders data, and the compare rule on small schemas."""

import json
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from synthforge.generate import GenerationContext, generate
from synthforge.generate._derive import apply_rules
from synthforge.model import Config, Schema
from synthforge.model import Schema as _Schema
from synthforge.rng import stream

ROOT = Path(__file__).resolve().parents[3]
PACKS = next((p for p in [
    ROOT / "code" / "test" / "fixtures",
    ROOT / "docs" / "Data and FAQs" / "UC08_SynthForge_Sample_Data" / "SynthForge_Sample_Data",
] if (p / "01_schemas").exists() or (p / "schemas").exists()), None)
pytestmark = pytest.mark.skipif(PACKS is None, reason="sample data not extracted")


def _load(pattern):
    return json.loads(next(PACKS.rglob(pattern)).read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def schema():
    return Schema.model_validate(_load("retail_orders.canonical.json"))


@pytest.fixture(scope="module")
def data(schema):
    """Every entity of P02, generated once with a shared context."""
    cfg = Config.model_validate(_load("P02*/input/generation_config.json"))
    ctx = GenerationContext(schema, cfg)
    return {e.name: list(generate(schema, cfg, e.name, ctx)) for e in schema.entities}


def test_r01_line_total_is_quantity_times_unit_price(data):
    """R01: every line_total equals quantity x unit_price, to 2 decimals."""
    assert all(r["line_total"] == (r["quantity"] * r["unit_price"]).quantize(Decimal("0.01"))
               for r in data["order_items"])


def test_r02_total_amount_is_sum_of_the_orders_lines(data):
    """R02: each order's total_amount equals the sum of its own lines (computed before the lines are emitted)."""
    sums = {}
    for r in data["order_items"]:
        sums[r["order_id"]] = sums.get(r["order_id"], Decimal(0)) + r["line_total"]
    assert all(o["total_amount"] == sums[o["order_id"]] for o in data["orders"])


def test_r03_shipped_date_present_only_for_shipped_or_delivered(data):
    """R03: shipped_date is set exactly when status is SHIPPED or DELIVERED."""
    for o in data["orders"]:
        assert (o["shipped_date"] is not None) == (o["status"] in ("SHIPPED", "DELIVERED"))


def test_r04_shipped_date_not_before_order_date(data):
    """R04: where shipped_date exists, it is on or after order_date."""
    assert all(o["shipped_date"] >= o["order_date"] for o in data["orders"] if o["shipped_date"])


def _rule_schema(operator):
    return _Schema.model_validate({
        "schema_id": "t", "schema_version": "1",
        "entities": [{"name": "e", "fields": [
            {"name": "a", "type": "date", "min": "2026-01-01", "max": "2026-12-31"},
            {"name": "b", "type": "date", "min": "2026-01-01", "max": "2026-12-31"}]}],
        "rules": [{"rule_id": "X", "entity": "e", "type": "compare", "left": "a", "operator": operator, "right": "b"}],
    })


@pytest.mark.parametrize("operator,ok", [
    (">", lambda a, b: a > b), (">=", lambda a, b: a >= b), ("<", lambda a, b: a < b), ("<=", lambda a, b: a <= b)])
def test_compare_fixes_a_violating_row_for_every_operator(operator, ok):
    """compare moves `left` just enough to satisfy >, >=, < or <= against `right`."""
    schema = _rule_schema(operator)
    rng = stream(1, "cmp")
    for day in (date(2026, 3, 1), date(2026, 6, 15), date(2026, 9, 9)):
        row = {"a": date(2026, 6, 15), "b": day}
        apply_rules(None, schema, schema.entities[0], row, rng, 0)
        assert ok(row["a"], row["b"])


def test_compare_at_the_edge_of_the_range_stays_valid():
    """If moving `left` would leave its range, a non-strict compare sets it equal to `right` instead."""
    schema = _rule_schema(">=")
    row = {"a": date(2026, 1, 1), "b": date(2026, 12, 31)}
    apply_rules(None, schema, schema.entities[0], row, stream(1, "edge"), 0)
    assert row["a"] >= row["b"] and row["a"] <= date(2026, 12, 31)

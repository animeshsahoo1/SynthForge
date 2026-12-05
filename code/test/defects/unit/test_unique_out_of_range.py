"""OUT_OF_RANGE on a unique field: every bad row gets its own value, so the ledger's one cause per row holds."""
from collections import Counter

from synthforge.defects import engine
from synthforge.defects.adapters.config import parse_config
from helpers import catalog
from oracle import findings
from packs_util import P01, clean_rows, pack_schema, profile


def run(params, count=6):
    schema, rows = pack_schema(P01), clean_rows(P01)
    config = parse_config({"config_id": "unique-oor", "seed": 12, "profile": "custom", "defects": [
        {"id": "D1", "defect_id": "OUT_OF_RANGE", "target": {"entity": "customers", "field": "customer_no"},
         "count": count, "params": params}]})
    plan = engine.make_plan(schema, config, catalog(), rows, profile("custom"))
    return schema, engine.inject(schema, config, catalog(), rows, plan)


def test_just_outside_values_on_a_unique_field_are_all_different():
    """Six rows pushed just above the maximum must not share one value (they used to all become max + 1)."""
    _, result = run({"mode": "just_outside", "side": "above"})
    values = [row["customer_no"] for row in result.rows["customers"] if row["customer_no"] > 999999]
    assert len(values) == 6 and len(set(values)) == 6


def test_far_values_on_a_unique_field_are_all_different():
    """The default far mode is also distinct per row."""
    _, result = run({"side": "above"})
    values = [row["customer_no"] for row in result.rows["customers"] if row["customer_no"] > 999999]
    assert len(values) == 6 and len(set(values)) == 6


def test_below_the_minimum_stays_below_and_distinct():
    """Below the minimum the values move further down, never back into range."""
    _, result = run({"mode": "just_outside", "side": "below"})
    values = [row["customer_no"] for row in result.rows["customers"] if row["customer_no"] < 100001]
    assert len(values) == 6 and len(set(values)) == 6


def test_each_bad_row_has_exactly_the_one_failure_the_ledger_names():
    """Reconciliation: the checker finds the range failure on each row and no 'unique' failure besides."""
    schema, result = run({"mode": "just_outside", "side": "above"})
    want = Counter((e.entity, int(e.record_position) - 1, e.expected_check) for e in result.ledger)
    assert Counter(findings(schema, result.rows)) == want


def test_a_non_unique_field_still_repeats_the_same_value():
    """Only unique and key fields are spread apart; other fields keep the earlier behaviour."""
    schema, rows = pack_schema(P01), clean_rows(P01)
    config = parse_config({"config_id": "plain-oor", "seed": 12, "profile": "custom", "defects": [
        {"id": "D1", "defect_id": "OUT_OF_RANGE", "target": {"entity": "order_items", "field": "quantity"},
         "count": 8, "params": {"mode": "just_outside", "side": "above"}}]})
    result = engine.inject(schema, config, catalog(), rows, engine.make_plan(schema, config, catalog(), rows, profile("custom")))
    too_big = [r["quantity"] for r in result.rows["order_items"] if r["quantity"] > 20]
    assert len(too_big) == 8 and set(too_big) == {21}

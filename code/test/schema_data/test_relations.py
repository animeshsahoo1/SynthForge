"""Keys and relationships on the P02 retail_orders schema: counts, links, uniqueness, determinism."""

import json
from collections import Counter
from pathlib import Path

import pytest

from synthforge.generate import GenerationContext, generate, resolve_volumes
from synthforge.generate.relations import dependency_order
from synthforge.model import Config, Schema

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


def make_config(**volume_overrides):
    data = _load("P02*/input/generation_config.json")
    data["volume"].update(volume_overrides)
    return Config.model_validate(data)


@pytest.fixture(scope="module")
def data(schema):
    """Every entity of P02, generated once with a shared context."""
    cfg = make_config()
    ctx = GenerationContext(schema, cfg)
    return {e.name: list(generate(schema, cfg, e.name, ctx)) for e in schema.entities}


def test_parents_come_before_children(schema):
    """Dependency order puts every parent entity ahead of its children."""
    order = dependency_order(schema)
    for rel in schema.relationships:
        assert order.index(rel.parent) < order.index(rel.child)


def test_resolved_volumes_equal_generated_rows(schema, data):
    """resolve_volumes is exact: it equals the number of rows generate() yields."""
    counts = resolve_volumes(schema, make_config())
    assert counts == {name: len(rows) for name, rows in data.items()}
    assert counts["orders"] == 80 and 80 <= counts["order_items"] <= 320


def test_no_broken_foreign_keys(data):
    """Every foreign key value exists in its parent (optional supplier_id may be None)."""
    ids = {k: {r[k] for r in data[e]} for e, k in
           [("customers", "customer_id"), ("orders", "order_id"), ("products", "sku"), ("suppliers", "supplier_id")]}
    assert all(r["customer_id"] in ids["customer_id"] for r in data["orders"])
    assert all(r["customer_id"] in ids["customer_id"] for r in data["loyalty_accounts"])
    assert all(r["order_id"] in ids["order_id"] for r in data["order_items"])
    assert all(r["sku"] in ids["sku"] for r in data["order_items"])
    assert all(r["supplier_id"] is None or r["supplier_id"] in ids["supplier_id"] for r in data["products"])


def test_primary_keys_and_unique_fields_have_no_duplicates(data):
    """Single keys, composite keys and unique fields (customer_no, email) never repeat."""
    for entity, cols in [("suppliers", ["supplier_id"]), ("products", ["sku"]), ("customers", ["customer_id"]),
                         ("customers", ["customer_no"]), ("customers", ["email"]),
                         ("orders", ["order_id"]), ("order_items", ["order_id", "line_no"])]:
        keys = [tuple(r[c] for c in cols) for r in data[entity]]
        assert len(keys) == len(set(keys)), (entity, cols)


def test_one_to_one_never_doubled(data):
    """Each customer has at most one loyalty account; about 60 % of customers have one."""
    owners = Counter(r["customer_id"] for r in data["loyalty_accounts"])
    assert max(owners.values()) == 1
    assert 10 <= len(owners) <= 38


def test_line_numbers_restart_at_one_per_order(data):
    """order_items.line_no counts 1, 2, 3... inside each order and every order has 1 to 4 lines."""
    by_order = {}
    for r in data["order_items"]:
        by_order.setdefault(r["order_id"], []).append(r["line_no"])
    assert len(by_order) == 80
    assert all(lines == list(range(1, len(lines) + 1)) and 1 <= len(lines) <= 4 for lines in by_order.values())


def test_sequential_and_meta_fields(data):
    """customer_no follows the sequential distribution; rows carry 1-based _position and _row_id."""
    assert [r["customer_no"] for r in data["customers"][:3]] == [100001, 100002, 100003]
    assert [r["_position"] for r in data["orders"][:2]] == [1, 2]
    assert data["orders"][0]["_row_id"] == "orders:1"


def test_config_date_range_applies(data):
    """orders.order_date stays inside the config's date_range (2026-06-01 to 2026-11-20)."""
    assert all("2026-06-01" <= r["order_date"].isoformat() <= "2026-11-20" for r in data["orders"])


def test_same_seed_same_rows_and_independent_of_call_order(schema, data):
    """Generating orders alone (parents built on demand) gives the same rows as the full run."""
    alone = list(generate(schema, make_config(), "orders"))
    assert alone == data["orders"]


def test_optional_parent_null_rate_and_weights_at_scale(schema):
    """With 2000 products ~15 % have no supplier; with 2000 orders DELIVERED is ~45 %."""
    cfg = make_config(suppliers=50, products=2000, orders=2000)
    ctx = GenerationContext(schema, cfg)
    products = list(generate(schema, cfg, "products", ctx))
    nulls = sum(r["supplier_id"] is None for r in products) / len(products)
    assert 0.11 < nulls < 0.19
    orders = list(generate(schema, cfg, "orders", ctx))
    assert 0.41 < sum(r["status"] == "DELIVERED" for r in orders) / len(orders) < 0.49


def test_pattern_with_too_few_values_fails_clearly(schema):
    """2000 suppliers cannot all get distinct SUP-### ids; the error names the field."""
    with pytest.raises(ValueError, match="suppliers.supplier_id"):
        list(generate(schema, make_config(suppliers=2000), "suppliers"))


def test_missing_volume_and_cycles_are_clear_errors(schema):
    """A config without a volume, or a schema with a cycle, is rejected with a message."""
    cfg = make_config()
    del cfg.volume["suppliers"]
    with pytest.raises(ValueError, match="no volume"):
        resolve_volumes(schema, cfg)
    d = _load("retail_orders.canonical.json")
    d["relationships"].append({"relationship_id": "RX", "parent": "order_items", "parent_key": ["order_id"],
                               "child": "customers", "child_key": ["customer_id"], "cardinality": "one_to_many"})
    with pytest.raises(ValueError, match="cycle"):
        dependency_order(Schema.model_validate(d))

"""A parent total that adds up its child rows works when the child size is a plain row count (as the UI sets it)."""

from decimal import Decimal

import pytest

from synthforge.generate import GenerationContext, generate, resolve_volumes
from synthforge.generate.check import ConfigError
from synthforge.generate.conformance import check_rows
from synthforge.model import Config, Schema

SCHEMA = {
    "schema_id": "s", "schema_version": "1.0.0",
    "entities": [
        {"name": "orders", "primary_key": ["order_id"], "fields": [
            {"name": "order_id", "type": "string", "required": True, "pattern": "^O-[0-9]{4}$"},
            {"name": "total", "type": "decimal", "required": True, "min": 0, "max": 1000000, "scale": 2}]},
        {"name": "lines", "primary_key": ["line_id"], "fields": [
            {"name": "line_id", "type": "string", "required": True, "pattern": "^L-[0-9]{5}$"},
            {"name": "order_id", "type": "string", "required": True},
            {"name": "amount", "type": "decimal", "required": True, "min": 1, "max": 500, "scale": 2}]}],
    "relationships": [{"relationship_id": "REL1", "parent": "orders", "child": "lines", "parent_key": ["order_id"],
                       "child_key": ["order_id"], "cardinality": "one_to_many"}],
    "rules": [{"rule_id": "R1", "entity": "orders", "type": "derived_sum", "target": "total", "relationship": "REL1", "child_field": "amount"}],
}


def config(orders=5, lines=17, seed=3):
    return Config.model_validate({"config_id": "c", "schema": {"path": "x", "format": "canonical_json"}, "seed": seed,
                                  "volume": {"orders": orders, "lines": lines}})


def rows(cfg):
    schema = Schema.model_validate(SCHEMA)
    ctx = GenerationContext(schema, cfg)
    return schema, {e.name: list(generate(schema, cfg, e.name, ctx)) for e in schema.entities}


def test_the_row_counts_are_exactly_what_was_asked():
    assert resolve_volumes(Schema.model_validate(SCHEMA), config()) == {"orders": 5, "lines": 17}


def test_every_order_total_is_the_sum_of_its_lines_and_the_data_conforms():
    cfg = config()
    schema, data = rows(cfg)
    assert check_rows(schema, data, cfg) == []
    for order in data["orders"]:
        mine = [l["amount"] for l in data["lines"] if l["order_id"] == order["order_id"]]
        assert order["total"] == sum(mine, Decimal(0))
    assert len(data["lines"]) == 17


def test_the_same_seed_gives_the_same_split_and_another_seed_a_different_one():
    split = lambda cfg: [l["order_id"] for l in rows(cfg)[1]["lines"]]
    assert split(config()) == split(config())
    assert split(config(seed=3)) != split(config(seed=4))


def test_a_child_with_no_parent_rows_is_refused():
    with pytest.raises(ConfigError, match="need parents"):
        resolve_volumes(Schema.model_validate(SCHEMA), config(orders=0))

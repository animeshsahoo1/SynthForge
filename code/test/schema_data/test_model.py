"""The organisers' sample schemas and configs must load into the model unchanged."""

import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from synthforge.model import ChildVolume, Config, Schema

ROOT = Path(__file__).resolve().parents[3]
SAMPLES = next(
    (p for p in [
        ROOT / "code" / "test" / "fixtures",
        ROOT / "docs" / "Data and FAQs" / "UC08_SynthForge_Sample_Data" / "SynthForge_Sample_Data",
    ] if (p / "01_schemas").exists() or (p / "schemas").exists()),
    None,
)
pytestmark = pytest.mark.skipif(SAMPLES is None, reason="sample data not extracted")

SCHEMAS = sorted(SAMPLES.rglob("*.canonical.json")) if SAMPLES else []
CONFIGS = sorted(SAMPLES.rglob("generation_config.json")) if SAMPLES else []


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


@pytest.mark.parametrize("path", SCHEMAS, ids=lambda p: p.name)
def test_canonical_schema_loads(path):
    schema = Schema.model_validate(load(path))
    assert schema.entities


@pytest.mark.parametrize("path", CONFIGS, ids=lambda p: p.parent.parent.name)
def test_generation_config_loads(path):
    cfg = Config.model_validate(load(path))
    assert cfg.seed is not None


def _retail():
    p = next(p for p in SCHEMAS if p.name == "retail_orders.canonical.json")
    return Schema.model_validate(load(p))


def test_retail_orders_shape():
    s = _retail()
    assert [e.name for e in s.entities] == [
        "suppliers", "products", "customers", "loyalty_accounts", "orders", "order_items"]
    assert len(s.relationships) == 5 and len(s.rules) == 4
    assert s.entity("order_items").primary_key == ["order_id", "line_no"]
    assert s.entity("orders").field("status").enum == ["NEW", "PAID", "SHIPPED", "DELIVERED", "CANCELLED"]
    assert s.relationship("REL1").optional_parent is True
    assert s.relationship("REL2").cardinality == "one_to_one"


def test_rule_keeps_type_specific_params():
    s = _retail()
    r04 = next(r for r in s.rules if r.rule_id == "R04")
    assert (r04.left, r04.operator, r04.right) == ("shipped_date", ">=", "order_date")


def test_p02_config_values():
    p = next(p for p in CONFIGS if "P02" in str(p))
    cfg = Config.model_validate(load(p))
    assert cfg.seed == 20261125
    assert cfg.volume["orders"] == 80
    items = cfg.volume["order_items"]
    assert isinstance(items, ChildVolume) and items.per_parent.max == 4
    assert cfg.volume["loyalty_accounts"].per_parent_probability == 0.6
    assert cfg.distributions["orders.status"].weights["DELIVERED"] == 45
    assert len(cfg.defects) == 21
    assert cfg.quality_mix.entities["orders"].bad_pct == 12


def test_nested_and_array_fields_load():
    p = next(p for p in SCHEMAS if "shipment_event.v1" in p.name)
    s = Schema.model_validate(load(p))
    e = s.entities[0]
    assert e.stream.event_key == "event_id"
    assert any(f.type == "object" and f.fields for f in e.fields)
    assert any(f.type == "array" and f.items for f in e.fields)


def test_bad_schema_gives_clear_errors():
    base = load(next(p for p in SCHEMAS if p.name == "retail_orders.canonical.json"))
    cases = {
        "unknown type": lambda d: d["entities"][0]["fields"][0].update(type="blob"),
        "min above max": lambda d: d["entities"][1]["fields"][3].update(min=5000),
        "empty enum": lambda d: d["entities"][0]["fields"][2].update(enum=[]),
        "bad parent": lambda d: d["relationships"][0].update(parent="nope"),
        "bad pk": lambda d: d["entities"][0].update(primary_key=["nope"]),
    }
    for name, mutate in cases.items():
        d = json.loads(json.dumps(base))
        mutate(d)
        with pytest.raises(ValidationError):
            Schema.model_validate(d)


def test_bad_config_gives_clear_errors():
    with pytest.raises(ValidationError):
        Config.model_validate({"schema": {}, "seed": 1,
                               "volume": {"x": {"relationship": "REL1"}}})  # no fan-out given
    with pytest.raises(ValidationError):
        Config.model_validate({"schema": {}, "seed": 1,
                               "distributions": {"a.b": {"type": "weighted"}}})  # no weights

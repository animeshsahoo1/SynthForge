"""Proof of accuracy: all generated ETL data passes an independent check, and the check catches faults."""

import copy
import json
from decimal import Decimal
from pathlib import Path

import pytest

from synthforge.generate import GenerationContext, generate, resolve_volumes
from synthforge.generate.conformance import check_rows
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


def config(pack="P02*", **changes):
    data = _load(f"{pack}/input/generation_config.json")
    for key, value in changes.items():
        data.setdefault(key, {}).update(value) if isinstance(value, dict) else data.__setitem__(key, value)
    return Config.model_validate(data)


def generate_all(schema, cfg):
    ctx = GenerationContext(schema, cfg)
    return {e.name: list(generate(schema, cfg, e.name, ctx)) for e in schema.entities}


# ---- generated data is exactly right -----------------------------------------------------------------

@pytest.mark.parametrize("label,changes", [
    ("P01 as shipped", {"pack": "P01*"}),
    ("P02 as shipped", {}),
    ("sparse profile", {"profile": "sparse"}),
    ("text seed", {"seed": "2026-11"}),
    ("another seed", {"seed": 7}),
    ("larger volumes", {"volume": {"suppliers": 300, "products": 800, "customers": 500, "orders": 1500}}),
    ("tiny volumes", {"volume": {"suppliers": 1, "products": 1, "customers": 1, "orders": 1}}),
])
def test_generated_data_passes_every_check(schema, label, changes):
    """Types, ranges, lengths, patterns, enums, keys, foreign keys, R01 to R04 and counts all hold."""
    cfg = config(**changes)
    data = generate_all(schema, cfg)
    problems = check_rows(schema, data, cfg, counts=resolve_volumes(schema, cfg))
    assert problems == [], f"{label}: {problems[:5]}"


def test_same_config_gives_identical_rows(schema):
    """Reproducibility: two full runs of the same config are equal, row for row."""
    cfg = config()
    assert generate_all(schema, cfg) == generate_all(schema, cfg)


def test_different_seed_gives_different_rows(schema):
    """A different seed changes the data (but it still passes every check)."""
    assert generate_all(schema, config())["customers"] != generate_all(schema, config(seed=99))["customers"]


# ---- the check itself works (each fault must be noticed) -----------------------------------------------

def _first(rows, **match):
    return next(r for r in rows if all(r[k] == v for k, v in match.items()))


FAULTS = [
    ("float money", lambda d: d["orders"][0].update(total_amount=12.5), "not a valid decimal"),
    ("wrong decimal places", lambda d: d["orders"][0].update(total_amount=Decimal("1.234")), "decimal places"),
    ("number out of range", lambda d: d["order_items"][0].update(quantity=99), "over the maximum"),
    ("bool as integer", lambda d: d["order_items"][0].update(quantity=True), "not a valid integer"),
    ("value not in enum", lambda d: d["orders"][0].update(status="LOST"), "is not in"),
    ("pattern broken", lambda d: d["suppliers"][0].update(supplier_id="X1"), "does not match"),
    ("too long text", lambda d: d["products"][0].update(product_name="x" * 61), "over 60"),
    ("empty required field", lambda d: d["customers"][0].update(email=None), "required but empty"),
    ("unsafe email domain", lambda d: d["customers"][0].update(email="a@gmail.com"), "not a valid email"),
    ("not a uuid", lambda d: d["customers"][0].update(customer_id="123"), "not a valid uuid"),
    ("date as text", lambda d: d["orders"][0].update(order_date="2026-07-18"), "not a valid date"),
    ("date out of range", lambda d: d["customers"][0].update(signup_date=__import__("datetime").date(2030, 1, 1)), "after the maximum"),
    ("outside config date_range", lambda d: d["orders"][0].update(order_date=__import__("datetime").date(2026, 1, 2)), "date_range"),
    ("duplicate primary key", lambda d: d["customers"][1].update(customer_id=d["customers"][0]["customer_id"]), "repeated"),
    ("duplicate unique field", lambda d: d["customers"][1].update(email=d["customers"][0]["email"]), "repeated"),
    ("duplicate composite key", lambda d: d["order_items"][1].update(order_id=d["order_items"][0]["order_id"], line_no=d["order_items"][0]["line_no"]), "repeated"),
    ("broken foreign key", lambda d: d["orders"][0].update(customer_id="11111111-1111-4111-8111-111111111111"), "no parent"),
    ("one-to-one doubled", lambda d: d["loyalty_accounts"][1].update(customer_id=d["loyalty_accounts"][0]["customer_id"]), "more than one child"),
    ("R01 line total", lambda d: d["order_items"][0].update(line_total=d["order_items"][0]["line_total"] + 1), "R01"),
    ("R02 order total", lambda d: d["orders"][0].update(total_amount=d["orders"][0]["total_amount"] + 1), "R02"),
    ("R03 missing shipped_date", lambda d: _first(d["orders"], status="DELIVERED").update(shipped_date=None), "required here"),
    ("R03 stray shipped_date", lambda d: _first(d["orders"], status="NEW").update(shipped_date=__import__("datetime").date(2026, 12, 1)), "must be empty"),
    ("R04 shipped before order", lambda d: _first(d["orders"], status="SHIPPED").update(shipped_date=__import__("datetime").date(2026, 1, 1)), "R04"),
    ("extra key", lambda d: d["suppliers"][0].update(surprise=1), "keys differ"),
    ("missing key", lambda d: d["suppliers"][0].pop("website"), "keys differ"),
    ("wrong position", lambda d: d["suppliers"][2].update(_position=9), "_position"),
    ("row dropped", lambda d: d["customers"].pop(), "expected 40 rows"),
]


@pytest.mark.parametrize("name,fault,expected", FAULTS, ids=[f[0] for f in FAULTS])
def test_check_notices_each_fault(schema, name, fault, expected):
    """Corrupt one thing in good data; the checker must report it (so a pass means something)."""
    cfg = config()
    data = copy.deepcopy(generate_all(schema, cfg))
    fault(data)
    problems = check_rows(schema, data, cfg, counts=resolve_volumes(schema, cfg))
    assert any(expected in p for p in problems), (name, problems[:3])

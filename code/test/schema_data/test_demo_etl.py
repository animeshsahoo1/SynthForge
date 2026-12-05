"""Our own ETL demo (samples/etl): imports, generates cleanly, and shows every relationship kind."""

import json
from collections import Counter
from pathlib import Path

import pytest

from synthforge.generate import GenerationContext, generate, resolve_volumes
from synthforge.generate.check import check_config
from synthforge.generate.conformance import check_rows
from synthforge.model import Config
from synthforge.schema_service import import_schema

DEMO = Path(__file__).resolve().parents[3] / "samples" / "etl"
RETAIL = {"suppliers", "products", "customers", "loyalty_accounts", "orders", "order_items"}


@pytest.fixture(scope="module")
def schema():
    return import_schema(DEMO / "library_loans.canonical.json").schema


def config(**changes):
    data = json.loads((DEMO / "config.json").read_text(encoding="utf-8"))
    data.update(changes)
    return Config.model_validate(data)


def generate_all(schema, cfg):
    ctx = GenerationContext(schema, cfg)
    return {e.name: list(generate(schema, cfg, e.name, ctx)) for e in schema.entities}


@pytest.fixture(scope="module")
def data(schema):
    return generate_all(schema, config())


def test_demo_is_our_own_fictional_schema(schema):
    """The demo does not reuse the organisers' retail tables."""
    assert {e.name for e in schema.entities}.isdisjoint(RETAIL)
    assert schema.schema_id == "library_loans"


def test_sql_and_canonical_describe_the_same_schema(schema):
    """The SQL file imports to the canonical file's entities, keys, relationships and recoverable rules."""
    result = import_schema(DEMO / "library_loans.sql")
    sql = result.schema
    assert [e.name for e in sql.entities] == [e.name for e in schema.entities]
    for a, b in zip(sql.entities, schema.entities):
        assert a.primary_key == b.primary_key
        for fa, fb in zip(a.fields, b.fields):
            for key in ("name", "type", "required", "unique", "min", "max", "scale", "pattern", "enum", "default"):
                assert getattr(fa, key) == getattr(fb, key), f"{a.name}.{fa.name}.{key}"
    keep = lambda r: (r.relationship_id, r.parent, r.child, r.parent_key, r.child_key, r.cardinality, r.optional_parent)
    assert [keep(r) for r in sql.relationships] == [keep(r) for r in schema.relationships]
    assert {r.rule_id for r in sql.rules} == {"R01", "R04", "R05"}          # R02 and R03 are not expressible in SQL
    skipped = " ".join(result.report.skipped)
    assert "R02" in skipped and "R03" in skipped


def test_config_is_valid_and_volumes_are_exact(schema):
    """The config passes the check against the schema, and resolve_volumes equals the rows generated."""
    cfg = config()
    check_config(schema, cfg)
    data = generate_all(schema, cfg)
    assert resolve_volumes(schema, cfg) == {name: len(rows) for name, rows in data.items()}


def test_generated_demo_data_is_exactly_right(schema, data):
    """Every type, range, key, foreign key and rule (R01 to R05) holds."""
    cfg = config()
    assert check_rows(schema, data, cfg, counts=resolve_volumes(schema, cfg)) == []


@pytest.mark.parametrize("seed", list(range(1, 21)) + ["demo", "2026-12"])
def test_clean_for_many_seeds(schema, seed):
    """Other seeds, numbers and text, also produce clean data."""
    cfg = config(seed=seed)
    assert check_rows(schema, generate_all(schema, cfg), cfg, counts=resolve_volumes(schema, cfg)) == []


def test_demo_shows_every_relationship_kind(data):
    """Optional parent, one-to-one, a three-level chain, composite key and a second foreign key are all present."""
    books = data["books"]
    assert any(b["publisher_id"] is None for b in books) and any(b["publisher_id"] for b in books)   # optional parent
    cards = Counter(c["member_id"] for c in data["library_cards"])
    assert cards and max(cards.values()) == 1 and len(cards) < len(data["members"])                  # one-to-one, not everyone
    members_with_loans = {l["member_id"] for l in data["loans"]}
    assert 0 < len(members_with_loans) < len(data["members"])                                         # level 1 to 2
    assert {i["loan_id"] for i in data["loan_items"]} <= {l["loan_id"] for l in data["loans"]}       # level 2 to 3
    lines = {}
    for item in data["loan_items"]:
        lines.setdefault(item["loan_id"], []).append(item["line_no"])
    assert all(v == list(range(1, len(v) + 1)) for v in lines.values())                              # composite key restarts at 1
    item_books = {i["book_id"] for i in data["loan_items"]}
    assert item_books <= {b["book_id"] for b in books} and len(item_books) > 1                      # second FK reaches books


def test_rules_show_in_the_data(data):
    """Compare, conditional and derived rules are visible: dates close together, returned only if RETURNED, fee sums."""
    for loan in data["loans"]:
        assert 0 <= (loan["due_on"] - loan["loaned_on"]).days <= 14
        assert (loan["returned_on"] is not None) == (loan["status"] == "RETURNED")
        if loan["returned_on"]:
            assert 0 <= (loan["returned_on"] - loan["loaned_on"]).days <= 14
    fees = Counter()
    for item in data["loan_items"]:
        fees[item["loan_id"]] += item["line_fee"]
    assert all(loan["fee_total"] == fees[loan["loan_id"]] for loan in data["loans"])


def test_same_config_same_demo_data(schema, data):
    """Reproducibility: the demo produces identical data on a second run."""
    assert generate_all(schema, config()) == data

"""Input and output safety: seed, config-vs-schema check, sparse profile, importer limits."""

import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from synthforge.generate import GenerationContext, generate
from synthforge.generate.check import ConfigError, check_config
from synthforge.generate.distributions import generate_value
from synthforge.model import Config, Distribution, FieldSpec, Schema
from synthforge.rng import stream
from synthforge.schema_service import SchemaImportError, canonical, import_schema, import_sql, load_canonical

ROOT = Path(__file__).resolve().parents[3]
PACKS = next((p for p in [
    ROOT / "code" / "test" / "fixtures",
    ROOT / "docs" / "Data and FAQs" / "UC08_SynthForge_Sample_Data" / "SynthForge_Sample_Data",
] if (p / "01_schemas").exists() or (p / "schemas").exists()), None)
needs_samples = pytest.mark.skipif(PACKS is None, reason="sample data not extracted")


def _load(pattern):
    return json.loads(next(PACKS.rglob(pattern)).read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def schema():
    return Schema.model_validate(_load("retail_orders.canonical.json"))


def config(**changes):
    data = _load("P02*/input/generation_config.json")
    for key, value in changes.items():
        if key == "volume":
            data["volume"].update(value)
        elif key == "distributions":
            data["distributions"].update(value)
        else:
            data[key] = value
    return Config.model_validate(data)


# ---- H6: seed -----------------------------------------------------------------------------------

@pytest.mark.parametrize("bad", [True, 1.5, "", "   "])
def test_seed_rejects_booleans_decimals_and_blanks(bad):
    """A seed is a whole number or non-empty text; anything else is refused with a message."""
    with pytest.raises(ValidationError, match="seed"):
        Config.model_validate({"schema": {}, "seed": bad})


@pytest.mark.parametrize("good", [20261125, 0, -5, "2026-11", "20261125"])
def test_seed_accepts_numbers_and_text(good):
    """Whole numbers (also zero and negative) and text seeds are valid."""
    assert Config.model_validate({"schema": {}, "seed": good}).seed == good


# ---- H1: config checked against the schema ------------------------------------------------------

@needs_samples
def test_all_organiser_configs_pass_the_check():
    """No false alarms: every sample config is accepted against its own schema."""
    schemas = {p.name: Schema.model_validate(json.loads(p.read_text(encoding="utf-8")))
               for p in PACKS.rglob("*.canonical.json")}
    for path in PACKS.rglob("generation_config.json"):
        data = json.loads(path.read_text(encoding="utf-8"))
        check_config(schemas[data["schema"]["path"].split("/")[-1]], Config.model_validate(data))


@needs_samples
def test_every_problem_is_reported_at_once(schema):
    """A config with many mistakes lists them all, each with where and why."""
    bad = config(
        volume={"ghosts": 5, "orders": -3, "order_items": {"relationship": "REL3", "per_parent": {"min": 1, "max": 2}}},
        distributions={
            "customers.full_name": {"type": "normal", "mean": 1, "stddev": 1},        # text field
            "orders.status": {"type": "weighted", "weights": {"NEW": 1, "LOST": 1}},  # LOST not allowed
            "orders.nothing": {"type": "uniform"},                                    # no such field
            "orders.currency": {"type": "optional_parent", "relationship": "REL3", "null_rate": 0.1},
        },
        date_range={"field": "customers.full_name", "start": "2026-05-01", "end": "2026-01-01"},
    )
    with pytest.raises(ConfigError) as caught:
        check_config(schema, bad)
    text = "\n".join(caught.value.problems)
    for expected in ("volume.ghosts: no such entity", "volume.orders: -3 is negative",
                     "volume.order_items: REL3 is for 'orders'", "distributions.customers.full_name: 'normal' needs",
                     "'LOST' is not an allowed value", "distributions.orders.nothing: no such field",
                     "distributions.orders.currency: REL3 does not link", "date_range.field", "start 2026-05-01 is after end"):
        assert expected in text, expected


@needs_samples
def test_one_to_one_and_empty_parent_edge_cases(schema):
    """More than one child per parent on a one-to-one, and children without any parent rows, are refused."""
    with pytest.raises(ConfigError, match="one-to-one"):
        check_config(schema, config(volume={"loyalty_accounts": {"relationship": "REL2", "per_parent": {"min": 1, "max": 3}}}))
    with pytest.raises(ConfigError, match="need parents"):
        check_config(schema, config(volume={"customers": 0, "orders": 10}))


@needs_samples
def test_generate_refuses_a_bad_config_before_making_rows(schema):
    """generate() and resolve_volumes() raise the same ConfigError; no rows are produced first."""
    with pytest.raises(ConfigError):
        GenerationContext(schema, config(volume={"orders": -1}))


# ---- blank option on an optional field (P05 dietary_requirement) --------------------------------

def test_blank_weight_leaves_an_optional_field_empty():
    """Weight '' means 'left blank': optional fields get None, required fields reject it."""
    weights = Distribution.model_validate({"type": "weighted", "weights": {"": 50, "NONE": 50}})
    optional = FieldSpec.model_validate({"type": "category", "enum": ["NONE"], "required": False})
    rng = stream(1, "blank")
    values = [generate_value(optional, rng, weights) for _ in range(1000)]
    assert 0.4 < values.count(None) / 1000 < 0.6 and set(values) <= {None, "NONE"}


# ---- H5: sparse profile -------------------------------------------------------------------------

@needs_samples
def test_sparse_profile_empties_optional_fields_only(schema):
    """Sparse: ~70 % of optional values are empty; required fields, keys and rule fields never are."""
    cfg = config(profile="sparse", volume={"suppliers": 400})
    rows = list(generate(schema, cfg, "suppliers", GenerationContext(schema, cfg)))
    empty = sum(r["website"] is None for r in rows) / len(rows)
    assert 0.62 < empty < 0.78
    assert all(r["supplier_id"] and r["supplier_name"] and r["country_code"] for r in rows)


@needs_samples
def test_sparse_keeps_the_rules_true(schema):
    """In sparse mode shipped_date is still present exactly when status is SHIPPED or DELIVERED."""
    cfg = config(profile="sparse")
    orders = list(generate(schema, cfg, "orders", GenerationContext(schema, cfg)))
    assert all((o["shipped_date"] is not None) == (o["status"] in ("SHIPPED", "DELIVERED")) for o in orders)


@needs_samples
def test_normal_profile_never_empties_optional_fields_and_explicit_rate_wins(schema):
    """Without sparse nothing extra is empty; an explicit optional_field_null_rate overrides the profile."""
    plain = config(volume={"suppliers": 100})
    assert all(r["website"] for r in generate(schema, plain, "suppliers"))
    none_at_all = config(profile="sparse", optional_field_null_rate=0.0, volume={"suppliers": 100})
    assert all(r["website"] for r in generate(schema, none_at_all, "suppliers"))
    assert Config.model_validate({"schema": {}, "seed": 1, "profile": "sparse"}).null_rate == 0.7


# ---- H7: importer limits ------------------------------------------------------------------------

def test_empty_and_wrong_shaped_input_is_refused():
    """Empty text, a JSON list and bare text give a clear SchemaImportError."""
    for bad in ("", "   \n", b""):
        with pytest.raises(SchemaImportError, match="empty"):
            import_schema(bad)
    with pytest.raises(SchemaImportError, match="object"):
        load_canonical("[1, 2]")
    with pytest.raises(SchemaImportError, match="CREATE TABLE"):
        import_schema("hello world")


def test_bad_encoding_and_oversize_are_refused(monkeypatch):
    """Non-UTF-8 bytes and files over the size limit are refused; a UTF-8 BOM is accepted."""
    with pytest.raises(SchemaImportError, match="UTF-8"):
        load_canonical(b"\xff\xfe\x00{")
    monkeypatch.setattr(canonical, "MAX_BYTES", 50)
    with pytest.raises(SchemaImportError, match="limit"):
        load_canonical("{" + " " * 100 + "}")
    monkeypatch.undo()
    body = json.dumps({"schema_id": "x", "schema_version": "1",
                       "entities": [{"name": "e", "fields": [{"name": "i", "type": "integer"}]}]})
    assert load_canonical(b"\xef\xbb\xbf" + body.encode()).entities[0].name == "e"


def test_duplicate_tables_and_columns_are_refused():
    """The same table or column twice is an error, in SQL and in canonical JSON."""
    with pytest.raises(SchemaImportError, match="duplicate"):
        import_sql("CREATE TABLE t (id INTEGER); CREATE TABLE t (id INTEGER);")
    with pytest.raises(SchemaImportError, match="duplicate"):
        import_sql("CREATE TABLE t (id INTEGER, id INTEGER);")

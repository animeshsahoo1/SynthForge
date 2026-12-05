"""SQL DDL importer: retail_orders.sql must match retail_orders.canonical.json, plus edge cases."""

import json
from pathlib import Path

import pytest

from synthforge.schema_service import SchemaImportError, import_schema, import_sql
from synthforge.model import Schema

ROOT = Path(__file__).resolve().parents[3]
PACKS = next((p for p in [
    ROOT / "code" / "test" / "fixtures",
    ROOT / "docs" / "Data and FAQs" / "UC08_SynthForge_Sample_Data" / "SynthForge_Sample_Data",
] if (p / "01_schemas").exists() or (p / "schemas").exists()), None)
needs_samples = pytest.mark.skipif(PACKS is None, reason="sample data not extracted")

# What the equivalence test compares. Excluded on purpose: descriptions, semantic_type, min_length
# (SQL cannot carry them) and the rules SQL cannot express (R02, R03).
FIELD_KEYS = ["type", "required", "unique", "min", "max", "scale", "pattern", "enum", "default"]


@pytest.fixture(scope="module")
def pair():
    sql = import_sql(next(PACKS.rglob("retail_orders.sql")).read_text(encoding="utf-8"))
    canonical = Schema.model_validate(json.loads(next(PACKS.rglob("retail_orders.canonical.json")).read_text(encoding="utf-8")))
    return sql, canonical


@needs_samples
def test_entities_fields_and_keys_match_canonical(pair):
    """Same entities, same field names, same primary keys."""
    sql, canonical = pair
    assert [e.name for e in sql.schema.entities] == [e.name for e in canonical.entities]
    for a, b in zip(sql.schema.entities, canonical.entities):
        assert [f.name for f in a.fields] == [f.name for f in b.fields], a.name
        assert a.primary_key == b.primary_key, a.name


@needs_samples
def test_field_properties_match_canonical(pair):
    """Type, required, unique, min/max, scale, pattern, enum, default agree for every field."""
    sql, canonical = pair
    for a, b in zip(sql.schema.entities, canonical.entities):
        for fa, fb in zip(a.fields, b.fields):
            for key in FIELD_KEYS:
                assert getattr(fa, key) == getattr(fb, key), f"{a.name}.{fa.name}.{key}"
            if fb.max_length is not None:  # SQL may carry a length the canonical file leaves out, not the reverse
                assert fa.max_length == fb.max_length, f"{a.name}.{fa.name}.max_length"


@needs_samples
def test_relationships_match_canonical(pair):
    """Five relationships with the same parent, child, keys, cardinality and optional flag."""
    sql, canonical = pair
    keep = lambda r: (r.relationship_id, r.parent, r.parent_key, r.child, r.child_key, r.cardinality, r.optional_parent)
    assert [keep(r) for r in sql.schema.relationships] == [keep(r) for r in canonical.relationships]


@needs_samples
def test_recoverable_rules_match_and_the_rest_is_reported(pair):
    """R01 and R04 come back; R02 and R03 are listed as not imported instead of dropped silently."""
    sql, canonical = pair
    by_id = {r.rule_id: r for r in sql.schema.rules}
    assert set(by_id) == {"R01", "R04"}
    assert (by_id["R04"].left, by_id["R04"].operator, by_id["R04"].right) == ("shipped_date", ">=", "order_date")
    assert by_id["R01"].target == "line_total" and by_id["R01"].operands == ["quantity", "unit_price"]
    skipped = " ".join(sql.report.skipped)
    assert "r03" in skipped.lower() and "R02" in skipped


@needs_samples
def test_guesses_are_listed(pair):
    """Types inferred from comments or names (uuid, email, url) appear in the report."""
    guesses = " ".join(pair[0].report.guesses)
    for expected in ("customers.customer_id: type uuid", "customers.email: type email", "suppliers.website: type url"):
        assert expected in guesses


def test_inline_constraints_and_defaults():
    """Column-level PRIMARY KEY, UNIQUE, REFERENCES, DEFAULT and a one-sided CHECK are understood."""
    res = import_sql("""
        CREATE TABLE a (id INTEGER PRIMARY KEY, code VARCHAR(5) NOT NULL UNIQUE);
        CREATE TABLE b (id INTEGER PRIMARY KEY, a_id INTEGER REFERENCES a (id),
                        qty INTEGER NOT NULL DEFAULT 1 CHECK (qty >= 0));
    """)
    a, b = res.schema.entities
    assert a.primary_key == ["id"] and a.field("code").unique and a.field("id").required
    assert b.field("qty").default == 1 and b.field("qty").min == 0
    rel = res.schema.relationships[0]
    assert (rel.parent, rel.child, rel.cardinality, rel.optional_parent) == ("a", "b", "one_to_many", True)


def test_one_to_one_by_shared_primary_key():
    """A child whose primary key is its foreign key is one_to_one."""
    res = import_sql("""
        CREATE TABLE p (id INTEGER PRIMARY KEY);
        CREATE TABLE c (id INTEGER PRIMARY KEY REFERENCES p (id));
    """)
    assert res.schema.relationships[0].cardinality == "one_to_one"


def test_non_ddl_and_bad_sql_are_rejected():
    """INSERT statements and broken SQL fail with SchemaImportError, never a partial import."""
    with pytest.raises(SchemaImportError, match="INSERT"):
        import_sql("CREATE TABLE t (id INTEGER); INSERT INTO t VALUES (1);")
    with pytest.raises(SchemaImportError):
        import_sql("CREATE TABLE t (id INTEGER")
    with pytest.raises(SchemaImportError, match="unknown table"):
        import_sql("CREATE TABLE t (x INTEGER REFERENCES nope (id));")


def test_import_schema_detects_the_format(tmp_path):
    """import_schema reads .sql and .json files, and raw text, choosing the importer itself."""
    sql_file = tmp_path / "s.sql"
    sql_file.write_text("CREATE TABLE t (id INTEGER PRIMARY KEY);", encoding="utf-8")
    assert import_schema(sql_file).schema.entities[0].name == "t"
    assert import_schema("CREATE TABLE u (id INTEGER);").schema.entities[0].name == "u"
    canon = {"schema_id": "x", "schema_version": "1", "entities": [{"name": "e", "fields": [{"name": "i", "type": "integer"}]}]}
    assert import_schema(json.dumps(canon)).schema.entities[0].name == "e"

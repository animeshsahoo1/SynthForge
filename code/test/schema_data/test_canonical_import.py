"""Canonical JSON importer: loading, error paths and format detection."""

import json

import pytest

from synthforge.schema_service import SchemaImportError, detect_format, load_canonical

MINIMAL = {
    "schema_id": "t", "schema_version": "1",
    "entities": [{"name": "a", "primary_key": ["id"], "fields": [{"name": "id", "type": "integer"}]}],
}


def test_loads_from_dict_text_and_file(tmp_path):
    """The same schema loads from a dict, from JSON text and from a file path."""
    p = tmp_path / "s.json"
    p.write_text(json.dumps(MINIMAL), encoding="utf-8")
    for source in (MINIMAL, json.dumps(MINIMAL), p):
        assert load_canonical(source).entities[0].name == "a"


def test_error_names_the_bad_path():
    """A bad value is reported with its location, e.g. entities[0].fields[0].type."""
    bad = json.loads(json.dumps(MINIMAL))
    bad["entities"][0]["fields"][0]["type"] = "blob"
    with pytest.raises(SchemaImportError) as exc:
        load_canonical(bad)
    assert any(p.startswith("entities[0].fields[0].type") for p in exc.value.problems)


def test_broken_json_is_reported_not_crashed():
    """Invalid JSON gives a SchemaImportError with the line number."""
    with pytest.raises(SchemaImportError) as exc:
        load_canonical("{ not json")
    assert "line 1" in exc.value.problems[0]


def test_detect_format():
    """JSON starts with '{'; SQL contains CREATE TABLE; anything else is rejected."""
    assert detect_format('  {"a": 1}') == "canonical_json"
    assert detect_format("create table t (id int);") == "sql_ddl"
    with pytest.raises(SchemaImportError):
        detect_format("hello")

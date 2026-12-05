"""Checks the sample packs never trigger, and malformed input."""

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from synthforge.validate import validate  # noqa: E402
from synthforge.validate.checks import validate_records  # noqa: E402

SCHEMA = {
    "schema_id": "mini",
    "entities": [
        {"name": "people", "primary_key": ["id"], "fields": [
            {"name": "id", "type": "integer", "required": True},
            {"name": "code", "type": "string", "unique": True},
            {"name": "price", "type": "decimal", "scale": 2},
            {"name": "born", "type": "date"},
            {"name": "seen", "type": "date"},
            {"name": "tags", "type": "array", "max_items": 2,
             "items": {"type": "category", "enum": ["A", "B"]}},
            {"name": "home", "type": "object", "fields": [
                {"name": "city", "type": "string", "required": True}]},
        ]},
        {"name": "cards", "primary_key": ["card"], "fields": [
            {"name": "card", "type": "integer", "required": True},
            {"name": "owner", "type": "integer", "required": True},
        ]},
    ],
    "relationships": [
        {"relationship_id": "REL1", "parent": "people", "parent_key": ["id"],
         "child": "cards", "child_key": ["owner"], "cardinality": "one_to_one"},
    ],
    "rules": [
        {"rule_id": "R01", "entity": "people", "type": "min_age", "field": "born",
         "reference": "seen", "years": 16},
    ],
}


def found(people, cards=()):
    data = {"people": people, "cards": list(cards)}
    return [(f.check, f.field) for f in validate_records(SCHEMA, data, True)]


@pytest.mark.parametrize("record, expected", [
    ({"tags": ["A", "B", "A"]}, [("array_size", "tags")]),
    ({"tags": ["Z"]}, [("enum", "tags")]),
    ({"tags": "A"}, [("type", "tags")]),
    ({"home": {}}, [("required", "home.city")]),
    ({"home": {"city": "Pune", "zip": "1"}}, [("unknown_field", "home.zip")]),
    ({"extra": 1}, [("unknown_field", "extra")]),
    ({"price": 1.234}, [("type", "price")]),
    ({"price": 10 ** 40}, []),
    ({"born": "0005-01-01", "seen": "0010-01-01"}, [("rule:R01", "born")]),
])
def test_field_cases(record, expected):
    assert found([{"id": 1, **record}]) == expected


def test_unique():
    assert found([{"id": 1, "code": "x"}, {"id": 2, "code": "x"}]) == [("unique", "code")]


def test_cardinality():
    cards = [{"card": 1, "owner": 1}, {"card": 2, "owner": 1}]
    assert found([{"id": 1}], cards) == [("cardinality", "owner")]


def write_output(root, folder, name, text):
    (root / "data" / folder).mkdir(parents=True)
    (root / "data" / folder / name).write_text(text, encoding="utf-8")


@pytest.mark.parametrize("folder, name, text", [
    ("csv", "people.csv", "id,code\n1,a,surplus\n"),
    ("csv", "people.csv", "id,code\n1\n"),
    ("json", "people.json", "{not json"),
    ("json", "people.json", '[{"id": NaN, "price": Infinity}]'),
    ("sql_insert", "x.sql", "INSERT INTO people (id"),
    ("xml", "people.xml", "<dataset><record>"),
])
def test_malformed_files_do_not_crash(tmp_path, folder, name, text):
    write_output(tmp_path, folder, name, text)
    report = validate(tmp_path, SCHEMA, write=False)
    json.dumps(report)
    assert report["summary"]["status"] == "FAIL"


@pytest.mark.parametrize("ledger", [
    "﻿entity,record_ref,expected_check,defect_id\npeople,1,required,NULL_VALUE\n",
    "entity,record_ref\npeople,1\n",
])
def test_odd_ledgers_do_not_crash(tmp_path, ledger):
    write_output(tmp_path, "json", "people.json", '[{"id": 1}]')
    (tmp_path / "anomaly_ledger.csv").write_text(ledger, encoding="utf-8")
    validate(tmp_path, SCHEMA, write=False)

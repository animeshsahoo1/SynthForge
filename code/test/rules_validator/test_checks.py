"""Unit tests for synthforge.validate.checks."""

import sys
from datetime import date, datetime, timezone
from decimal import Decimal
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from synthforge.validate import checks  # noqa: E402
from synthforge.validate.checks import Finding, validate_records  # noqa: E402

UUID = "49bf4868-cc8e-466f-8887-2430cea76e0a"
BAD = checks._BAD


# _parse

@pytest.mark.parametrize("kind, value, expected", [
    ("integer", "12", 12),
    ("integer", "-3", -3),
    ("decimal", "12.50", Decimal("12.50")),
    ("boolean", "true", True),
    ("boolean", "false", False),
    ("date", "2026-02-28", date(2026, 2, 28)),
    ("timestamp", "2026-02-28T10:00:00Z", datetime(2026, 2, 28, 10, tzinfo=timezone.utc)),
    ("uuid", UUID, UUID),
    ("email", "a.b@example.test", "a.b@example.test"),
    ("url", "https://example.com/x", "https://example.com/x"),
    ("string", "hello", "hello"),
])
def test_parse_accepts_text(kind, value, expected):
    assert checks._parse({"type": kind}, value, False) == expected


@pytest.mark.parametrize("kind, value", [
    ("integer", "3.5"),
    ("integer", "1e3"),
    ("integer", " 3"),
    ("integer", "١٢"),  # non-ASCII digits
    ("decimal", "abc"),
    ("decimal", "NaN"),
    ("decimal", "١.5"),
    ("boolean", "TRUE"),
    ("boolean", "1"),
    ("date", "2026-02-30"),
    ("date", "2026-13-05"),
    ("date", "28/02/2026"),
    ("timestamp", "2026-02-28 10:00:00"),
    ("timestamp", "2026-02-28T25:00:00Z"),
    ("uuid", "not-a-uuid"),
    ("uuid", UUID.replace("-", "")),
    ("email", "ada at example.test"),
    ("url", "example.com"),
    ("string", 5),
    ("array", "A"),
    ("object", []),
])
def test_parse_rejects_text(kind, value):
    assert checks._parse({"type": kind}, value, False) is BAD


@pytest.mark.parametrize("kind, value, valid", [
    ("integer", 3, True),
    ("integer", "3", False),
    ("integer", True, False),
    ("integer", 3.0, False),
    ("decimal", 3, True),
    ("decimal", Decimal("3.5"), True),
    ("decimal", "3.5", False),
    ("decimal", True, False),
    ("boolean", False, True),
    ("boolean", "false", False),
])
def test_parse_typed_formats_need_native_types(kind, value, valid):
    assert (checks._parse({"type": kind}, value, True) is not BAD) is valid


def test_parse_decimal_scale():
    field = {"type": "decimal", "scale": 2}
    assert checks._parse(field, "1.230", False) == Decimal("1.23")
    assert checks._parse(field, "1.234", False) is BAD


# Helpers

def test_key():
    assert checks._key({"a": 1, "b": "x"}, ["a", "b"]) == ("1", "x")
    for record in ({"a": 1}, {"a": 1, "b": None}, {"a": 1, "b": "  "}):
        assert checks._key(record, ["a", "b"]) is None


def test_fingerprint():
    first = checks._fingerprint({"a": 1, "b": 2, "sent": "x"}, {"sent"})
    assert first == checks._fingerprint({"b": 2, "a": 1, "sent": "y"}, {"sent"})
    assert first != checks._fingerprint({"a": 1, "b": 3}, {"sent"})


def test_finding_to_dict():
    result = Finding("e", "1", 1, "type", "f", "v").to_dict()
    assert result == {"entity": "e", "record_ref": "1", "record_position": 1,
                      "check": "type", "field": "f", "value": "v", "flag": False}


# One field, first failing check only

def field_check(field, value):
    out = []
    checks._check_value(field, value, "f", False, out)
    return [check for _, check, _ in out]


@pytest.mark.parametrize("field, value, expected", [
    ({"type": "string", "required": True}, None, ["required"]),
    ({"type": "string", "required": True}, "   ", ["required"]),
    ({"type": "string"}, None, []),
    ({"type": "category", "enum": ["A"]}, "B", ["enum"]),
    ({"type": "string", "min_length": 2}, "a", ["length"]),
    ({"type": "string", "min_length": 2, "max_length": 3}, "ab", []),
    ({"type": "string", "min_length": 2, "max_length": 3}, "abc", []),
    ({"type": "string", "max_length": 3}, "abcd", ["length"]),
    ({"type": "string", "pattern": "^[a-z]+$"}, "a<b", ["pattern"]),
    ({"type": "string", "pattern": "^[a-z]+$"}, "abc\n", ["pattern"]),
    ({"type": "string", "pattern": "^a\\$"}, "a$", []),
    ({"type": "string", "max_length": 2, "pattern": "^[a-z]+$"}, "<<<", ["length"]),
    ({"type": "integer", "min": 1, "max": 20}, "1", []),
    ({"type": "integer", "min": 1, "max": 20}, "20", []),
    ({"type": "integer", "min": 1, "max": 20}, "0", ["range"]),
    ({"type": "integer", "min": 1, "max": 20}, "21", ["range"]),
    ({"type": "decimal", "max": 999.99}, "999.99", []),
    ({"type": "decimal", "max": 999.99}, "1000.00", ["range"]),
    ({"type": "date", "min": "2026-01-01"}, "2025-12-31", ["range"]),
    ({"type": "timestamp", "max": "2026-01-01T00:00:00Z"}, "2026-01-01T00:00:01Z", ["range"]),
])
def test_check_value(field, value, expected):
    assert field_check(field, value) == expected


# validate_records

def text(name, **extra):
    return {"name": name, "type": "string", **extra}


SCHEMA = {
    "entities": [
        {"name": "orders", "primary_key": ["id"], "fields": [
            text("id", required=True), text("ref", unique=True),
            {"name": "total", "type": "decimal", "scale": 2}]},
        {"name": "lines", "primary_key": ["order_id", "no"], "fields": [
            text("order_id", required=True), {"name": "no", "type": "integer"},
            {"name": "qty", "type": "integer", "min": 1}, {"name": "amount", "type": "decimal"}]},
    ],
    "relationships": [
        {"relationship_id": "REL1", "parent": "orders", "parent_key": ["id"],
         "child": "lines", "child_key": ["order_id"], "cardinality": "one_to_many"}],
    "rules": [
        {"rule_id": "R02", "entity": "orders", "type": "derived_sum", "target": "total",
         "relationship": "REL1", "child_field": "amount"}],
}


def order(key="o1", total="10.00", **extra):
    return {"id": key, "total": total, **extra}


def line(no="1", order_id="o1", qty="1", amount="10.00"):
    return {"order_id": order_id, "no": no, "qty": qty, "amount": amount}


def run(orders, lines, anomaly_checks=()):
    findings = validate_records(SCHEMA, {"orders": orders, "lines": lines}, False, anomaly_checks)
    return [(f.entity, f.record_position, f.check) for f in findings]


def test_clean_data_has_no_findings():
    assert run([order()], [line()]) == []


def test_composite_record_ref():
    findings = validate_records(SCHEMA, {"lines": [line(qty="0")]}, False)
    assert [(f.record_ref, f.check, f.field, f.value) for f in findings] == [
        ("o1|1", "range", "qty", "0")]


def test_duplicate_record_reported_once():
    assert run([order(ref="a"), order(ref="a")], [line()]) == [("orders", 2, "duplicate_record")]


def test_reused_primary_key():
    assert run([order()], [line(), line(qty="2")]) == [("lines", 2, "primary_key_unique")]


def test_unique_field():
    orders = [order("o1", "0.00", ref="a"), order("o2", "0.00", ref="a")]
    assert run(orders, []) == [("orders", 2, "unique")]


def test_broken_foreign_key():
    assert run([order()], [line(), line("2", order_id="nope")]) == [
        ("lines", 2, "referential_integrity")]


def test_null_foreign_key_is_only_required():
    assert run([order("o1", "0.00")], [line(order_id=None)]) == [("lines", 1, "required")]


def test_derived_sum_violation():
    assert run([order(total="11.00")], [line()]) == [("orders", 1, "rule:R02")]


def test_derived_sum_skipped_when_a_line_is_invalid():
    assert run([order(total="11.00")], [line(qty="0")]) == [("lines", 1, "range")]


def test_rule_skipped_when_its_own_field_is_invalid():
    assert run([order(total="ten")], [line()]) == [("orders", 1, "type")]


def test_unsupported_rule_is_ignored_here():
    schema = {**SCHEMA, "rules": [{"rule_id": "X", "entity": "orders", "type": "mystery"}]}
    assert validate_records(schema, {"orders": [order()]}, False) == []


OUTLIER = [{"check": "outlier", "entity": "lines", "field": "qty", "k": 3}]


def test_outlier_is_a_flag():
    lines = [line(str(i), qty=q, amount="1.00") for i, q in enumerate("11223", 1)]
    lines.append(line("6", qty="50", amount="1.00"))
    findings = validate_records(SCHEMA, {"lines": lines}, False, OUTLIER)
    assert [(f.record_position, f.check, f.flag) for f in findings] == [(6, "outlier", True)]


def test_outlier_needs_four_values():
    lines = [line("1"), line("2"), line("3", qty="500")]
    assert run([order(total="30.00")], lines, OUTLIER) == []


def test_empty_input():
    assert validate_records(SCHEMA, {}, False) == []
    assert run([], []) == []

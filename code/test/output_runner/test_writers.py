"""Module 3 writers: format conventions, defects kept as injected, streaming, stable hashes."""

from __future__ import annotations

import csv
import io
import json
import os
import sqlite3
from datetime import date, datetime, timezone
from decimal import Decimal
from pathlib import Path

import pytest

from synthforge.writers import entity_order, sha256_file, write_entity, write_sql

ENTITY = {
    "name": "events",
    "fields": [
        {"name": "event_id", "type": "string"},
        {"name": "amount", "type": "decimal", "scale": 2},
        {"name": "active", "type": "boolean"},
        {"name": "day", "type": "date"},
        {"name": "at", "type": "timestamp"},
        {"name": "location", "type": "object", "fields": [
            {"name": "city", "type": "string"},
            {"name": "geo", "type": "object", "fields": [{"name": "lat", "type": "decimal"}]},
        ]},
        {"name": "tags", "type": "array", "items": {"type": "category"}},
        {"name": "note", "type": "string"},
    ],
}

ROW = {
    "_row_id": 7, "_position": 1,                       # metadata: never written
    "event_id": "E1",
    "amount": Decimal("12.50"),
    "active": True,
    "day": date(2026, 12, 5),
    "at": datetime(2026, 12, 5, 16, 0, tzinfo=timezone.utc),
    "location": {"city": "Springfield", "geo": {"lat": Decimal("1.250")}},
    "tags": ["FRAGILE", "PRIORITY"],
    "note": None,
}


def rows():
    yield dict(ROW)
    broken = dict(ROW, event_id="E2", amount="abc", active="Y")   # INVALID_TYPE, BOOLEAN_VARIANT
    del broken["note"]                                              # MISSING_FIELD
    broken["location"] = "Springfield"                              # WRONG_NESTING
    yield broken


def test_csv_conventions(tmp_path: Path):
    info = write_entity("csv", tmp_path / "events.csv", ENTITY, rows())
    text = (tmp_path / "events.csv").read_bytes().decode("utf-8")
    assert "\r" not in text and text.endswith("\n")
    got = list(csv.reader(io.StringIO(text)))
    assert got[0] == ["event_id", "amount", "active", "day", "at", "location.city",
                      "location.geo.lat", "tags", "note"]
    assert got[1] == ["E1", "12.50", "true", "2026-12-05", "2026-12-05T16:00:00Z",
                      "Springfield", "1.250", "FRAGILE|PRIORITY", ""]
    # broken values written exactly as injected; raw string of a broken object in its first column
    assert got[2][:3] == ["E2", "abc", "Y"] and got[2][5:7] == ["Springfield", ""] and got[2][8] == ""
    assert info["records"] == 2 and info["entity"] == "events" and info["unknown_keys"] == []


def test_json_keeps_missing_absent_and_null_null(tmp_path: Path):
    write_entity("json", tmp_path / "e.json", ENTITY, rows())
    data = json.loads((tmp_path / "e.json").read_text(encoding="utf-8"), parse_float=Decimal)
    assert data[0]["note"] is None
    assert "note" not in data[1]                 # missing stays missing
    assert data[0]["amount"] == Decimal("12.5")  # JSON number, organisers' convention
    assert data[1]["amount"] == "abc"
    assert "_row_id" not in data[0]
    assert list(data[0]) == [f["name"] for f in ENTITY["fields"]]


def test_json_layout_matches_standard_indent(tmp_path: Path):
    plain = [{"a": 1, "b": [1, 2], "c": {"d": "x"}}, {"a": 2, "b": [], "c": {}}]
    entity = {"name": "t", "fields": [{"name": n} for n in "abc"]}
    write_entity("json", tmp_path / "t.json", entity, plain)
    assert (tmp_path / "t.json").read_text() == json.dumps(plain, indent=2) + "\n"


def test_jsonl_and_empty_files(tmp_path: Path):
    write_entity("jsonl", tmp_path / "e.jsonl", ENTITY, rows())
    lines = (tmp_path / "e.jsonl").read_text(encoding="utf-8").splitlines()
    assert len(lines) == 2 and json.loads(lines[0])["tags"] == ["FRAGILE", "PRIORITY"]
    assert write_entity("json", tmp_path / "x.json", ENTITY, [])["records"] == 0
    assert json.loads((tmp_path / "x.json").read_text()) == []


def test_unicode_and_csv_special_characters(tmp_path: Path):
    tricky = dict(ROW, event_id="Zoë, \"Nguyễn\"\nline2", note="=1+2")   # formula kept as injected
    write_entity("csv", tmp_path / "u.csv", ENTITY, [tricky])
    back = list(csv.reader(io.StringIO((tmp_path / "u.csv").read_text(encoding="utf-8"))))
    assert back[1][0] == tricky["event_id"] and back[1][8] == "=1+2"


def test_unknown_keys_reported_for_flat_formats(tmp_path: Path):
    info = write_entity("csv", tmp_path / "e.csv", ENTITY, [dict(ROW, surprise=1)])
    assert info["unknown_keys"] == ["surprise"]
    write_entity("json", tmp_path / "e.json", ENTITY, [dict(ROW, surprise=1)])
    assert json.loads((tmp_path / "e.json").read_text())[0]["surprise"] == 1


def test_same_input_same_bytes_and_hash_matches_file(tmp_path: Path):
    for fmt in ("csv", "json", "jsonl"):
        a = write_entity(fmt, tmp_path / "a" / f"e.{fmt}", ENTITY, rows())
        b = write_entity(fmt, tmp_path / "b" / f"e.{fmt}", ENTITY, rows())
        assert a["sha256"] == b["sha256"] == sha256_file(Path(a["path"]))
        assert a["bytes"] == Path(a["path"]).stat().st_size


def test_streaming_does_not_need_a_list(tmp_path: Path):
    def many():
        for i in range(5000):
            yield {"event_id": f"E{i}", "amount": Decimal("1.00")}
    assert write_entity("csv", tmp_path / "m.csv", ENTITY, many())["records"] == 5000


SCHEMA = {
    "schema_id": "shop", "schema_version": "1.0.0",
    "entities": [
        {"name": "items", "fields": [{"name": "item_id", "type": "integer"},
                                     {"name": "order_id", "type": "integer"},
                                     {"name": "price", "type": "decimal", "scale": 2}]},
        {"name": "orders", "fields": [{"name": "order_id", "type": "integer"},
                                      {"name": "customer_id", "type": "integer"},
                                      {"name": "note", "type": "string"}]},
        {"name": "customers", "fields": [{"name": "customer_id", "type": "integer"},
                                         {"name": "referred_by", "type": "integer"},
                                         {"name": "vip", "type": "boolean"}]},
    ],
    "relationships": [
        {"parent": "orders", "child": "items"},
        {"parent": "customers", "child": "orders"},
        {"parent": "customers", "child": "customers"},   # self-reference: ignored for ordering
    ],
}


def test_sql_parents_first_and_loads(tmp_path: Path):
    assert entity_order(SCHEMA) == ["customers", "orders", "items"]
    data = {
        "customers": [{"customer_id": 1, "referred_by": None, "vip": True}],
        "orders": [{"order_id": 10, "customer_id": 1, "note": "it's \"fine\""}],
        "items": [{"item_id": 100, "order_id": 10, "price": Decimal("9.90")}],
    }
    info = write_sql(tmp_path / "shop.sql", SCHEMA, data)
    assert info["records"] == 3 and info["entity"] == "all" and info["format"] == "sql_insert"
    db = sqlite3.connect(":memory:")
    db.execute("PRAGMA foreign_keys = ON")
    db.execute('CREATE TABLE "customers" ("customer_id" INTEGER PRIMARY KEY, "referred_by" INTEGER, "vip" BOOLEAN)')
    db.execute('CREATE TABLE "orders" ("order_id" INTEGER PRIMARY KEY, "customer_id" INTEGER REFERENCES customers, "note" TEXT)')
    db.execute('CREATE TABLE "items" ("item_id" INTEGER PRIMARY KEY, "order_id" INTEGER REFERENCES orders, "price" TEXT)')
    db.executescript((tmp_path / "shop.sql").read_text(encoding="utf-8"))
    assert db.execute("SELECT note FROM orders").fetchone()[0] == "it's \"fine\""
    assert "9.90" in (tmp_path / "shop.sql").read_text()   # scale kept in the file
    assert db.execute("SELECT count(*) FROM items").fetchone()[0] == 1


def test_sql_layout_like_the_samples(tmp_path: Path):
    schema = {"schema_id": "s", "schema_version": "2.0", "entities": [
        {"name": "order", "fields": [{"name": "id", "type": "integer"}, {"name": "loc", "type": "object",
                                                                         "fields": [{"name": "city"}]}]},
        {"name": "empty", "fields": [{"name": "x"}]}], "relationships": []}
    write_sql(tmp_path / "s.sql", schema, {"order": [{"id": 1, "loc": {"city": "X"}}]})
    assert (tmp_path / "s.sql").read_text() == (
        "-- INSERT statements for schema s 2.0\n"
        "-- Parent tables first so the file loads with foreign keys enabled.\n"
        "\n-- order: 1 rows\n"
        'INSERT INTO "order" (id, "loc.city") VALUES (1, \'X\');\n'   # reserved word and dotted name quoted
        "\n-- empty: 0 rows\n")
    assert not list(tmp_path.glob(".*.part"))                         # spool files cleaned up


def test_entity_order_keeps_a_valid_schema_order():
    schema = {"entities": [{"name": n} for n in ("suppliers", "products", "customers", "orders")],
              "relationships": [{"parent": "suppliers", "child": "products"},
                                {"parent": "customers", "child": "orders"}]}
    assert entity_order(schema) == ["suppliers", "products", "customers", "orders"]
    swapped = dict(schema, entities=[{"name": n} for n in ("orders", "products", "suppliers", "customers")])
    assert entity_order(swapped) == ["suppliers", "products", "customers", "orders"]


def test_sql_cycle_falls_back_to_schema_order():
    cyclic = {"entities": [{"name": "a"}, {"name": "b"}],
              "relationships": [{"parent": "a", "child": "b"}, {"parent": "b", "child": "a"}]}
    assert entity_order(cyclic) == ["a", "b"]


def test_unknown_format_is_a_clear_error(tmp_path: Path):
    with pytest.raises(ValueError, match="unknown per-entity format"):
        write_entity("docx", tmp_path / "x", ENTITY, [])


# --- Matches the organisers' sample pack byte for byte (runs once fixtures are copied) ---

def _p02_output() -> Path | None:
    candidates = [Path(__file__).resolve().parents[1] / "fixtures"]
    if os.environ.get("SYNTHFORGE_SAMPLES"):
        candidates.insert(0, Path(os.environ["SYNTHFORGE_SAMPLES"]))
    for base in candidates:
        hits = sorted(base.glob("**/P02_retail_orders_mixed_quality/output"))
        if hits:
            return hits[0]
    return None


@pytest.mark.skipif(_p02_output() is None, reason="sample pack P02 not copied into code/test/fixtures yet")
@pytest.mark.parametrize("fmt", ["csv", "json"])
def test_rewriting_p02_reproduces_its_files(tmp_path: Path, fmt: str):
    out = _p02_output()
    for src in sorted((out / "data" / fmt).glob(f"*.{fmt}")):
        if fmt == "csv":
            with open(src, newline="", encoding="utf-8") as fh:
                reader = csv.DictReader(fh)
                entity = {"name": src.stem, "fields": [{"name": n} for n in reader.fieldnames]}
                records = [{k: v for k, v in r.items() if v != ""} for r in reader]
        else:
            records = json.loads(src.read_text(encoding="utf-8"), parse_float=Decimal)
            names = list(dict.fromkeys(k for r in records for k in r))
            entity = {"name": src.stem, "fields": [{"name": n} for n in names]}
        info = write_entity(fmt, tmp_path / src.name, entity, records)
        assert info["sha256"] == sha256_file(src), f"{src.name} differs from the sample pack"

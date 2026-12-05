"""Module 3 runner: chains stages, streams, reproducible, ledger from first pass only."""

from __future__ import annotations

import json
from pathlib import Path

from synthforge.runner import Stages, run, standins
from synthforge.writers import sha256_file

SCHEMA = {
    "schema_id": "shop", "schema_version": "1.0.0",
    "entities": [
        {"name": "orders", "fields": [{"name": "order_id", "type": "uuid"},
                                      {"name": "customer_id", "type": "integer"},
                                      {"name": "total", "type": "decimal", "scale": 2, "min": 1, "max": 99}]},
        {"name": "customers", "fields": [{"name": "customer_id", "type": "integer"},
                                         {"name": "email", "type": "email"},
                                         {"name": "address", "type": "object",
                                          "fields": [{"name": "city", "type": "string"}]}]},
    ],
    "relationships": [{"parent": "customers", "child": "orders"}],
}
CONFIG = {"config_id": "C1", "seed": 42, "volume": {"customers": 5, "orders": 12},
          "outputs": {"formats": ["csv", "json", "jsonl", "sql", "parquet"]}}


def test_end_to_end_with_standins(tmp_path: Path):
    r = run(SCHEMA, CONFIG, tmp_path / "pack", make_zip=True)
    m = r.manifest
    assert m["record_counts"] == {"customers": 5, "orders": 12}
    assert r.skipped_formats == ["parquet"] and m["skipped_formats"] == ["parquet"]
    for o in m["outputs"]:
        assert sha256_file(r.pack_root / o["path"]) == o["sha256"]
    sql = (r.pack_root / "output/data/sql_insert/shop_inserts.sql").read_text()   # the samples' name
    assert sql.index("INSERT INTO customers") < sql.index("INSERT INTO orders")
    assert "sql_insert" in {o["format"] for o in m["outputs"]}             # config said "sql": an alias
    assert r.zip_path and r.zip_path.exists()


def test_same_seed_same_fingerprint_new_seed_differs(tmp_path: Path):
    a = run(SCHEMA, CONFIG, tmp_path / "a").manifest
    b = run(SCHEMA, CONFIG, tmp_path / "b").manifest
    c = run(SCHEMA, dict(CONFIG, seed=43), tmp_path / "c").manifest
    assert a["fingerprint"] == b["fingerprint"] != c["fingerprint"]


def test_injected_rows_and_ledger_reach_the_pack_once(tmp_path: Path):
    def inject(schema, config, plan, entity, rows):
        ledger = []

        def gen():
            for row in rows:
                if entity == "orders" and row["_position"] == 3:
                    ledger.append({"config_rule_id": "D01", "case_class": "bad", "defect_id": "NULL_VALUE",
                                   "entity": entity, "record_position": 3, "field": "total",
                                   "original_value": row["total"], "injected_value": None,
                                   "expected_check": "required"})
                    row = dict(row, total=None)
                yield row
        return gen(), ledger

    r = run(SCHEMA, CONFIG, tmp_path / "p", stages=Stages(inject=inject))
    assert r.ledger_rows == 1                       # 4 formats wrote orders, ledger counted once
    data = json.loads((r.pack_root / "output/data/json/orders.json").read_text())
    assert data[2]["total"] is None


def test_validator_fills_results(tmp_path: Path):
    r = run(SCHEMA, CONFIG, tmp_path / "p", stages=Stages(validate=lambda root: {"status": "PASS"}))
    assert json.loads((r.pack_root / "output/manifest.json").read_text())["results"] == {"status": "PASS"}


def test_standin_generate_is_a_lazy_generator():
    rows = standins.generate(SCHEMA, CONFIG, "orders")
    assert iter(rows) is rows


def test_large_entities_regenerate_and_match_cached_output(tmp_path: Path):
    cached = run(SCHEMA, CONFIG, tmp_path / "a").manifest
    streamed = run(SCHEMA, dict(CONFIG, runner={"cache_rows_up_to": 3}), tmp_path / "b").manifest
    assert cached["fingerprint"] == streamed["fingerprint"]

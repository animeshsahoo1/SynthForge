"""Module 3 pack: layout, inputs copied, ledger columns, manifest hashes, deterministic ZIP."""

from __future__ import annotations

import csv
import json
import zipfile
from decimal import Decimal
from pathlib import Path

from synthforge.pack import LEDGER_COLUMNS, PackLayout, build_manifest, write_ledger, write_manifest, write_zip
from synthforge.writers import sha256_file, write_entity

SCHEMA = {"schema_id": "s", "schema_version": "1.0.0",
          "entities": [{"name": "t", "fields": [{"name": "id", "type": "integer"},
                                                 {"name": "v", "type": "decimal", "scale": 2}]}]}
CONFIG = {"config_id": "C1", "seed": 7, "profile": "valid", "formats": ["csv", "json"]}


def build(root: Path) -> dict:
    layout = PackLayout(root)
    layout.write_inputs(SCHEMA, CONFIG)
    rows = [{"id": i, "v": Decimal("1.50")} for i in range(3)]
    files = [write_entity(f, layout.data_path(f, "t"), SCHEMA["entities"][0], rows) for f in ("csv", "json")]
    files.append(write_ledger(layout.ledger_path, [{"config_rule_id": "D01", "case_class": "bad",
                                                     "defect_id": "NULL_VALUE", "entity": "t",
                                                     "record_ref": "1", "record_position": 2, "field": "v",
                                                     "original_value": Decimal("1.50"), "injected_value": None,
                                                     "expected_check": "required"}], pack_id="C1"))
    m = build_manifest(layout=layout, schema=SCHEMA, config=CONFIG, files=files, record_counts={"t": 3})
    write_manifest(layout.manifest_path, m)
    return m


def test_layout_and_inputs(tmp_path: Path):
    m = build(tmp_path)
    assert (tmp_path / "output/data/csv/t.csv").exists() and (tmp_path / "output/data/json/t.json").exists()
    assert json.loads((tmp_path / "input/generation_config.json").read_text()) == CONFIG
    assert json.loads((tmp_path / "input/schema.canonical.json").read_text()) == SCHEMA
    assert (tmp_path / "SYNTHETIC_DATA_NOTICE.md").exists()
    assert m["results"] is None and "generated_at" not in m
    assert m["schema"]["file"] == "input/schema.canonical.json"
    paths = [o["path"] for o in m["outputs"]]
    assert paths == sorted(paths) and "output/data/csv/t.csv" in paths
    for o in m["outputs"]:
        assert o["sha256"] == sha256_file(tmp_path / o["path"])


def test_ledger_columns(tmp_path: Path):
    build(tmp_path)
    rows = list(csv.reader(open(tmp_path / "output/anomaly_ledger.csv", encoding="utf-8")))
    assert rows[0] == LEDGER_COLUMNS
    assert rows[1][:3] == ["L0001", "C1", "D01"] and rows[1][9:11] == ["1.50", ""]


def test_rerun_identical_and_zip_deterministic(tmp_path: Path):
    a, b = build(tmp_path / "a"), build(tmp_path / "b")
    assert a["fingerprint"] == b["fingerprint"]
    assert sha256_file(tmp_path / "a/output/manifest.json") == sha256_file(tmp_path / "b/output/manifest.json")
    za = write_zip(tmp_path / "a", tmp_path / "a.zip")
    zb = write_zip(tmp_path / "b", tmp_path / "b.zip")
    assert sha256_file(za) == sha256_file(zb)
    names = zipfile.ZipFile(za).namelist()
    assert names == sorted(names) and "output/manifest.json" in names


def test_different_seed_changes_config_hash(tmp_path: Path):
    a = build(tmp_path / "a")
    CONFIG["seed"] = 8
    try:
        b = build(tmp_path / "b")
    finally:
        CONFIG["seed"] = 7
    assert a["config_sha256"] != b["config_sha256"]

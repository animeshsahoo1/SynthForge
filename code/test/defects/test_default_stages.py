"""default_stages(): the runner produces a pack from our generator and defect engine with one call."""

import json
from pathlib import Path

from synthforge.planner import default_stages
from synthforge.runner import run

SAMPLES = Path(__file__).resolve().parents[3] / "samples" / "etl"


def test_runner_with_default_stages_writes_pack_with_ledger(tmp_path):
    schema = json.loads((SAMPLES / "library_loans.canonical.json").read_text(encoding="utf-8"))
    config = json.loads((SAMPLES / "config_small_defects.json").read_text(encoding="utf-8"))
    config["output"] = {**config.get("output", {}), "formats": ["csv", "jsonl"]}
    result = run(schema, config, tmp_path / "pack", default_stages(), make_zip=True)
    assert result.ledger_rows > 0
    assert result.zip_path and result.zip_path.exists()
    assert result.manifest["applied_rules"]


def test_same_seed_gives_identical_zip_bytes(tmp_path):
    schema = json.loads((SAMPLES / "library_loans.canonical.json").read_text(encoding="utf-8"))
    config = json.loads((SAMPLES / "config_small_defects.json").read_text(encoding="utf-8"))
    config["output"] = {**config.get("output", {}), "formats": ["csv"]}
    a = run(schema, config, tmp_path / "a", default_stages(), make_zip=True).zip_path.read_bytes()
    b = run(schema, config, tmp_path / "b", default_stages(), make_zip=True).zip_path.read_bytes()
    assert a == b

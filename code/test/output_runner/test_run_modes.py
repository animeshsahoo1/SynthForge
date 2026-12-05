"""run() in API and pipeline mode: a full pack from the real generator and defect engine, checked by the validator.

Uses the organisers' P04 (API) and P03 (pipeline) configs from the sample zip.
"""

import json
import zipfile
from pathlib import Path

import pytest

from synthforge.generate import ConfigError
from synthforge.planner import default_stages
from synthforge.runner import run
from synthforge.validate import validate

ZIP = Path(__file__).resolve().parents[3] / "docs" / "Data and FAQs" / "UC08_SynthForge_Sample_Data.zip"


@pytest.fixture(scope="module")
def samples(tmp_path_factory):
    target = tmp_path_factory.mktemp("samples")
    with zipfile.ZipFile(ZIP) as archive:
        archive.extractall(target)
    return target / "SynthForge_Sample_Data"


def load(samples, prefix):
    pack = next((samples / "03_sample_packs").glob(f"{prefix}_*"))
    config = json.loads((pack / "input" / "generation_config.json").read_text(encoding="utf-8"))
    schema = json.loads((samples / config["schema"]["path"]).read_text(encoding="utf-8"))
    return schema, config


def make_pack(samples, prefix, out, monkeypatch):
    monkeypatch.setenv("SYNTHFORGE_SAMPLES", str(samples))
    schema, config = load(samples, prefix)
    stages = default_stages(validate=lambda root: validate(root, schema, config))
    return run(schema, config, out, stages, make_zip=True), schema, config


def test_api_pack_has_every_file_and_validator_agrees(samples, tmp_path, monkeypatch):
    result, _, _ = make_pack(samples, "P04", tmp_path / "pack", monkeypatch)
    data = result.pack_root / "output" / "data"
    for name in ("requests.jsonl", "responses.jsonl", "expected_validation_outcomes.csv", "batch_request.json",
                 "batch_response.json", "response_contract_cases.jsonl"):
        assert (data / name).is_file(), name
    assert result.ledger_rows == 17                       # the organisers' P04 count
    summary = result.manifest["results"]["summary"]
    assert (summary["status"], summary["missed_defects"], summary["unexplained_findings"]) == ("PASS", 0, 0)
    assert result.manifest["results"]["problems"] == []
    assert result.manifest["record_counts"] == {"appointment_request": 28, "appointment_created": 4}


def test_api_responses_follow_the_ledger(samples, tmp_path, monkeypatch):
    result, _, _ = make_pack(samples, "P04", tmp_path / "pack", monkeypatch)
    lines = [json.loads(x) for x in (result.pack_root / "output/data/responses.jsonl").read_text(encoding="utf-8").splitlines()]
    assert len(lines) == 20                               # 8 valid + 12 invalid single requests
    bad = [x for x in lines if x["response"]["status"] == 422]
    assert len(bad) == 12 and all(x["response"]["body"]["errors"] for x in bad)
    assert all(not any(k.startswith("_") for k in x["response"]["body"]) for x in lines)


def test_pipeline_pack_missing_batch_and_checkpoints(samples, tmp_path, monkeypatch):
    result, _, config = make_pack(samples, "P03", tmp_path / "pack", monkeypatch)
    data = result.pack_root / "output" / "data"
    hours = sorted(p.parent.name for p in (data / "shipment_events").rglob("part-00000.jsonl"))
    assert len(hours) == 11 and "hour=05" not in hours   # batch 5 is missing on purpose
    checkpoints = (data / "_checkpoints.jsonl").read_text(encoding="utf-8").splitlines()
    assert len(checkpoints) == 11
    assert 95 <= result.ledger_rows <= 115               # the organisers' P03 has 105; schema-drift rows follow the batch sizes
    summary = result.manifest["results"]["summary"]
    assert (summary["status"], summary["missed_defects"], summary["unexplained_findings"]) == ("PASS", 0, 0)


def test_pipeline_rows_hold_no_internal_tags(samples, tmp_path, monkeypatch):
    result, _, _ = make_pack(samples, "P03", tmp_path / "pack", monkeypatch)
    for path in (result.pack_root / "output/data/shipment_events").rglob("*.jsonl"):
        for line in path.read_text(encoding="utf-8").splitlines():
            assert not any(k.startswith("_") for k in json.loads(line))


@pytest.mark.parametrize("prefix", ["P03", "P04"])
def test_same_seed_gives_identical_pack(samples, tmp_path, monkeypatch, prefix):
    a, _, _ = make_pack(samples, prefix, tmp_path / "a", monkeypatch)
    b, _, _ = make_pack(samples, prefix, tmp_path / "b", monkeypatch)
    assert a.manifest["fingerprint"] == b.manifest["fingerprint"]
    assert a.zip_path.read_bytes() == b.zip_path.read_bytes()


def test_pipeline_with_unfindable_drift_schema_says_so(samples, tmp_path, monkeypatch):
    schema, config = load(samples, "P03")
    monkeypatch.delenv("SYNTHFORGE_SAMPLES", raising=False)
    monkeypatch.delenv("SYNTHFORGE_SAMPLE_DIR", raising=False)
    monkeypatch.chdir(tmp_path)
    with pytest.raises(ConfigError, match="shipment_event.v2"):
        run(schema, config, tmp_path / "pack", default_stages())

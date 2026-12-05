"""API mode end to end: generator, engine, runner and validator, for each way a config can ask for cases."""
import copy
import csv
import json
from collections import Counter

import pytest

from synthforge.planner import default_stages
from synthforge.runner import run
from synthforge.validate import validate
from packs_util import P04, SAMPLE, pack_config, pack_dir

REQUEST = "appointment_request"


def p04():
    config = copy.deepcopy(pack_config(P04).raw)
    return json.loads((SAMPLE / config["schema"]["path"]).read_text(encoding="utf-8")), config


def profile_only(config, name, valid=20):
    config = copy.deepcopy(config)
    config.pop("defects")
    config["profile"] = name
    config["api"]["valid_cases"] = valid
    config["api"]["batch"]["invalid_items_from"] = []
    config["api"]["response_contract_cases"]["invalid_from"] = []
    return config


def settings():
    schema, config = p04()
    weighted = copy.deepcopy(config)
    for rule in weighted["defects"]:
        if rule["id"].startswith("D"):
            rule.pop("count")
            rule["weight"] = 1
    edges = copy.deepcopy(config)
    edges["boundary_cases"] = [{"id": "BV1", "target": {"entity": REQUEST, "field": "vehicle.model_year"},
                                "params": {"side": "max"}},
                               {"id": "BV2", "target": {"entity": REQUEST, "field": "end_time"},
                                "params": {"side": "rule_edge", "rule": "R02"}}]
    return {"as written": config, "negative profile": profile_only(config, "negative"),
            "boundary profile": profile_only(config, "boundary"), "weighted rules": weighted,
            "boundary cases": edges}


def build(schema, config, folder, make_zip=False):
    return run(schema, config, folder, default_stages(validate=lambda root: validate(root, schema, config)),
               make_zip=make_zip)


def read_csv(path):
    with open(path, encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


@pytest.mark.parametrize("name", list(settings()))
def test_every_setting_passes_the_validator(tmp_path, name):
    schema = p04()[0]
    result = build(schema, settings()[name], tmp_path / "pack")
    summary = result.manifest["results"]["summary"]
    assert (summary["status"], summary["missed_defects"], summary["unexplained_findings"]) == ("PASS", 0, 0)
    assert result.ledger_rows > 0


def test_p04_through_the_runner_matches_the_sample(tmp_path):
    schema, config = p04()
    build(schema, config, tmp_path / "pack")
    out, sample = tmp_path / "pack" / "output", pack_dir(P04) / "output"
    ledger = lambda rows: Counter((r["config_rule_id"], r["defect_id"], r["field"], r["expected_check"]) for r in rows)
    assert ledger(read_csv(out / "anomaly_ledger.csv")) == ledger(read_csv(sample / "anomaly_ledger.csv"))
    outcome = lambda rows: Counter((r["case_id"][:5], r["case_class"], r["expected_status"], r["expected_errors"])
                                   for r in rows)
    assert outcome(read_csv(out / "data" / "expected_validation_outcomes.csv")) == \
        outcome(read_csv(sample / "data" / "expected_validation_outcomes.csv"))


@pytest.mark.parametrize("name", ["negative profile", "boundary cases"])
def test_same_config_gives_identical_zip_bytes(tmp_path, name):
    schema = p04()[0]
    first = build(schema, settings()[name], tmp_path / "a", make_zip=True).zip_path.read_bytes()
    second = build(schema, settings()[name], tmp_path / "b", make_zip=True).zip_path.read_bytes()
    assert first == second

"""API mode: what cannot be done is reported with a reason, never a crash; anomalies stay valid requests."""
import copy
import json

import pytest

from synthforge.defects.adapters.api_rows import read_api_pack
from synthforge.defects.adapters.config import parse_config
from synthforge.defects.providers import api
from synthforge.planner import make_api_plan
from helpers import catalog
from oracle import findings
from packs_util import P04, SAMPLE, pack_config, pack_dir, pack_schema, profile

REQUEST = "appointment_request"
PROFILES = sorted(p.stem for p in (SAMPLE / "02_generation_config" / "profiles").glob("*.json"))


def schema_raw():
    return json.loads((SAMPLE / pack_config(P04).raw["schema"]["path"]).read_text(encoding="utf-8"))


def config_with(defects, **api):
    raw = copy.deepcopy(pack_config(P04).raw)
    raw["defects"] = defects
    raw["api"]["batch"]["invalid_items_from"] = []
    raw["api"]["response_contract_cases"]["invalid_from"] = []
    raw["api"].update(api)
    return raw


def one(defect_id, target=None, **extra):
    return {"id": "X1", "defect_id": defect_id, "target": target or {"entity": REQUEST}, "count": 1, **extra}


@pytest.mark.parametrize("defect_id,target,reason", [
    ("DUPLICATE_RECORD", None, "not available in API mode"),
    ("DUPLICATE_KEY", {"entity": "appointment_created"}, "not available in API mode"),
    ("ORPHAN_RECORD", {"relationship": "none"}, "not available in API mode"),
    ("MISSING_BATCH", None, "needs pipeline mode"),
    ("LATE_OR_OUT_OF_ORDER_EVENT", None, "needs pipeline mode"),
    ("NOT_A_DEFECT", None, "not a defect in the catalog"),
])
def test_unusable_rule_is_a_shortfall_with_a_reason(defect_id, target, reason):
    result = make_api_plan(schema_raw(), config_with([one(defect_id, target)]))
    assert [(s.rule_id, reason in s.reason) for s in result.shortfalls] == [("X1", True)]
    assert result.ledger == []  # the profile does not step in for a rule that was named and refused
    assert all(c["case_class"] == "valid" for c in result.cases)


def test_a_missing_rule_id_in_invalid_from_is_reported():
    raw = config_with([one("INVALID_ENUM", {"entity": REQUEST, "field": "service_code"})])
    raw["api"]["batch"]["invalid_items_from"] = ["NOPE"]
    result = make_api_plan(schema_raw(), raw)
    assert any(s.rule_id == "NOPE" and "not a defect rule" in s.reason for s in result.shortfalls)


def test_refused_rules_get_no_bodies():
    plain = make_api_plan(schema_raw(), config_with([]))
    refused = make_api_plan(schema_raw(), config_with([one("DUPLICATE_RECORD")]))
    assert len(refused.cases) == len(plain.cases)


def test_an_outlier_is_a_valid_request_that_is_flagged():
    # The sample's own bodies (years 2000s) against a schema whose upper limit leaves room above the outlier fence.
    schema = pack_schema(P04)
    schema.entity(REQUEST).field("vehicle.model_year").max = 3000
    config = parse_config(config_with([one("VALUE_OUTLIER", {"entity": REQUEST, "field": "vehicle.model_year"})]))
    result = api.run(schema, config, catalog(), read_api_pack(pack_dir(P04), schema), profile("negative"))
    [entry] = result.ledger
    case = next(c for c in result.cases if c["case_id"] == entry.record_ref)
    assert (entry.case_class, case["case_class"], case["expected_status"]) == ("anomaly", "valid", 201)


@pytest.mark.parametrize("name", PROFILES)
def test_every_profile_alone_runs_and_each_case_fails_as_expected(name):
    raw = config_with([], valid_cases=15)
    raw.pop("defects")
    raw["profile"] = name
    result = make_api_plan(schema_raw(), raw)
    schema = pack_schema(P04)
    for case in result.cases:
        rows = {e.name: [] for e in schema.entities}
        rows[case["entity"]] = [case["body"]]
        wanted = [e.split(":", 1)[1] for e in case["expected_errors"].split(";") if e]
        assert [check for _, _, check in findings(schema, rows)] == wanted, (name, case["case_id"])

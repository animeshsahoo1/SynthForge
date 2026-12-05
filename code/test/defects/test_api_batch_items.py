"""API mode, batch items and response cases: body defects work per item, request-level faults are refused clearly."""
import copy

import pytest

from synthforge.api.samples import base_config, sample_schema
from synthforge.planner import default_stages, make_api_plan
from synthforge.runner import run
from synthforge.validate import validate

SCHEMA = sample_schema("api")
BASE = base_config("api")
REQUEST = SCHEMA["entities"][0]["name"]


def config_with(defect_id, rule, where="batch"):
    cfg = copy.deepcopy(BASE)
    cfg["defects"] = [{"id": "B1", "defect_id": defect_id, "count": 1, **rule}]
    cfg["api"]["batch"]["invalid_items_from"] = ["B1"] if where == "batch" else []
    cfg["api"]["response_contract_cases"]["invalid_from"] = ["B1"] if where == "response" else []
    return cfg


def validated(tmp_path, cfg):
    result = run(SCHEMA, cfg, tmp_path / "pack", default_stages(validate=lambda root: validate(root, SCHEMA, cfg)))
    return result.manifest["results"]["summary"]


@pytest.mark.parametrize("defect_id,rule,check", [
    ("UNKNOWN_FIELD", {"target": {"entity": REQUEST}, "params": {"name": "discount_pct"}}, "unknown_field"),
    ("ARRAY_DUPLICATE_ITEMS", {"target": {"entity": REQUEST, "field": "extras"}}, "array_unique"),
    ("INVALID_ENUM", {"target": {"entity": REQUEST, "field": "room_type"}}, "enum"),
])
def test_body_defect_on_a_batch_item_gets_its_own_422(tmp_path, defect_id, rule, check):
    cfg = config_with(defect_id, rule)
    plan = make_api_plan(SCHEMA, cfg)
    [item] = [c for c in plan.cases if c["case_id"].startswith("BATCH-") and c["case_class"] == "invalid"]
    assert item["expected_status"] == 422 and item["expected_errors"].endswith(f":{check}")
    summary = validated(tmp_path, cfg)
    assert (summary["status"], summary["missed_defects"], summary["unexplained_findings"]) == ("PASS", 0, 0)


@pytest.mark.parametrize("defect_id", ["MALFORMED_JSON", "WRONG_CONTENT_TYPE", "MISSING_REQUIRED_HEADER"])
@pytest.mark.parametrize("where", ["batch", "response"])
def test_request_level_fault_on_an_item_or_response_is_refused(tmp_path, defect_id, where):
    cfg = config_with(defect_id, {"target": {"entity": REQUEST}}, where)
    plan = make_api_plan(SCHEMA, cfg)
    assert [s.rule_id for s in plan.shortfalls] == ["B1"]
    assert plan.ledger == []
    assert validated(tmp_path, cfg)["status"] == "PASS"


def test_a_contract_break_is_a_response_case_even_when_invalid_from_omits_it():
    cfg = copy.deepcopy(BASE)
    cfg["api"]["response_contract_cases"]["invalid_from"] = []
    plan = make_api_plan(SCHEMA, cfg)
    broken = [e for e in plan.ledger if e.defect_id == "RESPONSE_CONTRACT_BREAK"]
    assert broken and all(e.record_ref.startswith("RSP-") for e in broken)

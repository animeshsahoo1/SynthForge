"""API mode, single requests: the quality mix and the profile apply as they do to dataset rows."""
import copy
from collections import Counter

import pytest

from synthforge.defects.adapters.api_rows import read_api_pack
from synthforge.defects.adapters.config import parse_config
from synthforge.defects.planner.precedence import budget
from synthforge.defects.providers import api
from helpers import catalog
from oracle import findings
from packs_util import P04, pack_config, pack_dir, pack_schema, profile

REQUEST = "appointment_request"


def config_with(defects=None, bad_pct=None, profile_id="negative", **api_settings):
    raw = copy.deepcopy(pack_config(P04).raw)
    raw["profile"] = profile_id
    if defects is None:
        raw.pop("defects")
        raw["api"]["batch"]["invalid_items_from"] = []
        raw["api"]["response_contract_cases"]["invalid_from"] = []
    else:
        raw["defects"] = defects
    if bad_pct is not None:
        raw["quality_mix"] = {"dataset": {"bad_pct": bad_pct}}
    raw["api"].update(api_settings)
    return parse_config(raw)


def run(config):
    schema = pack_schema(P04)
    return schema, api.run(schema, config, catalog(), read_api_pack(pack_dir(P04), schema), profile(config.profile))


def singles(result):
    return [c for c in result.cases if c["case_id"].startswith("API-")]


def each_case_fails_as_expected(schema, result):
    for case in result.cases:
        rows = {e.name: [] for e in schema.entities}
        rows[case["entity"]] = [case["body"]]
        found = [check for _, _, check in findings(schema, rows)]
        wanted = [e.split(":", 1)[1] for e in case["expected_errors"].split(";") if e]
        assert found == wanted, case


def rule(rule_id, defect_id, field, **how):
    return {"id": rule_id, "defect_id": defect_id, "target": {"entity": REQUEST, "field": field}, **how}


@pytest.mark.parametrize("bad_pct", [None, 25, 50])
@pytest.mark.parametrize("seed", [1, 2, 3])
def test_profile_only_follows_the_bad_percentage(bad_pct, seed):
    config = config_with(bad_pct=bad_pct)
    config.seed = seed
    schema, result = run(config)
    pct = bad_pct if bad_pct is not None else profile("negative")["quality_mix"]["bad_pct"]
    cases = singles(result)
    assert len(cases) == config.raw["api"]["valid_cases"]  # the profile turns valid requests invalid, adds none
    assert sum(c["case_class"] == "invalid" for c in cases) == budget(len(cases), pct)
    assert {e.config_rule_id[:4] for e in result.ledger} == {"AUTO"}
    each_case_fails_as_expected(schema, result)


def test_weighted_and_percentage_rules_share_the_budget():
    config = config_with([rule("P1", "INVALID_ENUM", "service_code", percentage=25),
                          rule("W1", "NULL_VALUE", "vehicle.make", weight=2),
                          rule("W2", "MISSING_FIELD", "customer_ref", weight=1)], bad_pct=50, valid_cases=12)
    schema, result = run(config)
    made = Counter(e.config_rule_id for e in result.ledger)
    assert len(singles(result)) == 12  # no extra bodies for rules that share a budget
    assert made["P1"] == 3  # 25 % of 12
    assert made["W1"] + made["W2"] == 3 and made["W1"] == 2  # what is left of 50 %, shared 2 : 1
    each_case_fails_as_expected(schema, result)


def test_counted_rules_still_add_invalid_requests():
    config = config_with([rule("C1", "INVALID_ENUM", "service_code", count=3)], bad_pct=0, valid_cases=5)
    _, result = run(config)
    assert len(singles(result)) == 8
    assert sum(c["case_class"] == "invalid" for c in singles(result)) == 3


def test_naming_only_a_response_rule_leaves_the_requests_clean():
    raw_rule = {"id": "R1", "defect_id": "MISSING_FIELD", "target": {"entity": "appointment_created",
                                                                       "field": "appointment_id"}}
    config = config_with([raw_rule])
    config.raw["api"]["response_contract_cases"]["invalid_from"] = ["R1"]
    _, result = run(config)
    assert all(c["case_class"] == "valid" for c in singles(result))
    assert [e.config_rule_id for e in result.ledger] == ["R1"]  # no count: one response case


def test_a_batch_rule_without_a_count_stands_for_one_item():
    config = config_with([rule("B1", "INVALID_ENUM", "service_code", weight=1)])
    config.raw["api"]["batch"]["invalid_items_from"] = ["B1"]
    _, result = run(config)
    batch = [c for c in result.cases if c["case_id"].startswith("BATCH-")]
    assert len(batch) == config.raw["api"]["batch"]["valid_items"] + 1
    assert sum(c["case_class"] == "invalid" for c in batch) == 1


def test_applied_rules_list_the_profile_rules():
    _, result = run(config_with())
    made = Counter(e.config_rule_id for e in result.ledger)
    listed = {r["id"]: r for r in result.applied_rules}
    assert set(made) <= set(listed)
    assert all(listed[i]["actual_rows"] == n and listed[i]["group"] == "single" for i, n in made.items())


def test_reruns_are_identical():
    first = run(config_with(bad_pct=40))[1]
    again = run(config_with(bad_pct=40))[1]
    assert [e.as_record() for e in first.ledger] == [e.as_record() for e in again.ledger]
    assert [c["expected_errors"] for c in first.cases] == [c["expected_errors"] for c in again.cases]

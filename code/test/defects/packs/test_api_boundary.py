"""API mode: boundary cases are valid requests with a value exactly on a limit (expected 201)."""
import copy
from collections import Counter

import pytest

import json

from synthforge.defects.fields import parse_timestamp, value_at
from synthforge.planner import make_api_plan
from oracle import findings
from packs_util import P04, SAMPLE, pack_config, pack_schema

REQUEST = "appointment_request"
EDGES = [("vehicle.model_year", {"side": "min"}), ("vehicle.model_year", {"side": "max"}),
         ("vehicle.make", {"side": "max_length"}), ("notes", {"side": "max_length"}),
         ("add_ons", {"side": "max_items"}), ("end_time", {"side": "rule_edge", "rule": "R01"}),
         ("end_time", {"side": "rule_edge", "rule": "R02"})]


def config_with(boundary, defects=True, profile_id="negative"):
    raw = copy.deepcopy(pack_config(P04).raw)
    raw["profile"] = profile_id
    raw["boundary_cases"] = boundary
    if not defects:
        raw.pop("defects")
        raw["api"]["batch"]["invalid_items_from"] = []
        raw["api"]["response_contract_cases"]["invalid_from"] = []
    return raw


def edges():
    return [{"id": f"BV{i}", "target": {"entity": REQUEST, "field": f}, "params": p} for i, (f, p) in enumerate(EDGES, 1)]


def run(config):
    """Clean bodies from the generator, as the runner makes them."""
    raw_schema = json.loads((SAMPLE / config["schema"]["path"]).read_text(encoding="utf-8"))
    return pack_schema(P04), make_api_plan(raw_schema, config)


def body_findings(schema, case):
    rows = {e.name: [] for e in schema.entities}
    rows[case["entity"]] = [case["body"]]
    return findings(schema, rows)


@pytest.mark.parametrize("seed", [1, 2, 3])
def test_every_boundary_case_is_a_valid_request(seed):
    config = config_with(edges())
    config["seed"] = seed
    schema, result = run(config)
    cases = {c["case_id"]: c for c in result.cases}
    placed = [e for e in result.ledger if e.case_class == "boundary_valid"]
    assert {e.config_rule_id for e in placed} == {f"BV{i}" for i in range(1, len(EDGES) + 1)}
    for entry in placed:
        case = cases[entry.record_ref]
        assert (case["case_class"], case["expected_status"], entry.expected_check) == ("valid", 201, "none")
        assert body_findings(schema, case) == []


def test_boundary_cases_add_requests_and_leave_the_invalid_ones_alone():
    without = run(config_with([]))[1]
    with_edges = run(config_with(edges()))[1]
    count = lambda r, cls: sum(c["case_class"] == cls for c in r.cases if c["case_id"].startswith("API-"))
    assert count(with_edges, "valid") == count(without, "valid") + len(EDGES)
    assert count(with_edges, "invalid") == count(without, "invalid")


def test_rule_edges_sit_exactly_on_the_rule():
    schema, result = run(config_with(edges()))
    cases = {c["case_id"]: c for c in result.cases}
    for entry in result.ledger:
        if entry.config_rule_id not in ("BV6", "BV7"):
            continue
        body = cases[entry.record_ref]["body"]
        gap = parse_timestamp(value_at(body, "end_time")) - parse_timestamp(value_at(body, "start_time"))
        assert gap.total_seconds() == (1 if entry.config_rule_id == "BV6" else 240 * 60)


def test_a_boundary_case_on_the_response_entity_is_reported():
    boundary = [{"id": "BVX", "target": {"entity": "appointment_created", "field": "status"},
                 "params": {"side": "value", "value": "WAITLISTED"}}]
    _, result = run(config_with(boundary))
    assert [(s.rule_id, "request entity" in s.reason) for s in result.shortfalls] == [("BVX", True)]


def test_boundary_profile_alone_gives_boundary_and_invalid_requests():
    config = config_with([], defects=False, profile_id="boundary")
    config["api"]["valid_cases"] = 20
    schema, result = run(config)
    classes = Counter(e.case_class for e in result.ledger)
    assert classes["boundary_valid"] > 0 and classes["bad"] > 0
    for case in result.cases:
        wanted = [e.split(":", 1)[1] for e in case["expected_errors"].split(";") if e]
        assert [check for _, _, check in body_findings(schema, case)] == wanted

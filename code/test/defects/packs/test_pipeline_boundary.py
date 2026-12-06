"""Pipeline mode: boundary cases are valid events with a value exactly on a limit, left where they were delivered."""
import copy
import json

import pytest

from synthforge.defects.fields import parse_timestamp
from synthforge.planner import default_stages, make_pipeline_plan
from synthforge.runner import run
from synthforge.validate import validate
from packs_util import P03, SAMPLE, pack_config

NEXT = "01_schemas/event_pipeline/shipment_event.v2.canonical.json"
STREAM = "shipment_events"
EDGES = [{"id": "BV1", "target": {"entity": STREAM, "field": "weight_kg"}, "params": {"side": "min"}},
         {"id": "BV2", "target": {"entity": STREAM, "field": "weight_kg"}, "params": {"side": "max"}},
         {"id": "BV3", "target": {"entity": STREAM, "rule": "R01"}, "params": {"side": "rule_edge"}}]


def load(path):
    return json.loads((SAMPLE / path).read_text(encoding="utf-8"))


def p03(cases, defects=True, **changes):
    config = copy.deepcopy(pack_config(P03).raw)
    config["boundary_cases"] = copy.deepcopy(cases)
    if not defects:
        config["defects"] = []
    config.update(changes)
    return load(config["schema"]["path"]), config


def plan(pair):
    return make_pipeline_plan(pair[0], pair[1], load(NEXT))


def rows_by_ref(result):
    return {f"{path}:{i}": (path, row) for path, rows in result.partitions.items() for i, row in enumerate(rows, 1)}


@pytest.fixture
def validated(tmp_path, monkeypatch):
    monkeypatch.setenv("SYNTHFORGE_SAMPLES", str(SAMPLE))

    def check(pair):
        schema, config = pair
        result = run(schema, config, tmp_path / "pack",
                     default_stages(validate=lambda root: validate(root, schema, config)), make_zip=False)
        summary = result.manifest["results"]["summary"]
        return summary["status"], summary["missed_defects"], summary["unexplained_findings"]

    return check


@pytest.mark.parametrize("seed", [1, 2])
@pytest.mark.parametrize("defects", [True, False])
def test_boundary_cases_are_planted_and_pass(validated, seed, defects):
    pair = p03(EDGES, defects, seed=seed)
    result = plan(pair)
    placed = {e.config_rule_id: e for e in result.ledger if e.case_class == "boundary_valid"}
    assert set(placed) == {"BV1", "BV2", "BV3"} and result.shortfalls == []
    rows = rows_by_ref(result)
    assert float(rows[placed["BV1"].record_position][1]["weight_kg"]) == 0.1
    assert float(rows[placed["BV2"].record_position][1]["weight_kg"]) == 70
    _, edge = rows[placed["BV3"].record_position]
    assert parse_timestamp(edge["ingest_time"]) == parse_timestamp(edge["event_time"])
    assert validated(pair) == ("PASS", 0, 0)


@pytest.mark.parametrize("seed", [1, 2])
def test_a_boundary_event_stays_in_its_batch_and_carries_nothing_else(seed):
    result = plan(p03(EDGES, seed=seed))
    rows = rows_by_ref(result)
    others = {e.record_position for e in result.ledger if e.case_class != "boundary_valid" and e.record_position}
    start = parse_timestamp("2026-11-24T00:00:00Z")
    for entry in (e for e in result.ledger if e.case_class == "boundary_valid"):
        path, row = rows[entry.record_position]
        hour = (parse_timestamp(row["event_time"]) - start).total_seconds() // 3600
        assert f"hour={int(hour):02d}/" in path and entry.record_position not in others


def test_boundary_cases_can_be_kept_to_some_batches():
    cases = [{**EDGES[1], "target": {**EDGES[1]["target"], "batches": [9]}}]
    [entry] = [e for e in plan(p03(cases)).ledger if e.config_rule_id == "BV2"]
    assert "hour=09/" in entry.record_position


def test_a_boundary_case_that_cannot_be_planted_says_why():
    for target, text in [
        ({"entity": STREAM, "field": "event_time"}, "would move the event"),
        ({"entity": STREAM, "field": "checkpoint_id"}, "change how it was delivered"),
        ({"entity": "parcels", "field": "weight_kg"}, "the stream's events"),
        ({"entity": STREAM, "field": "weight_kg", "batches": [30]}, "names no batch"),
    ]:
        result = plan(p03([{"id": "BVX", "target": target, "params": {"side": "max"}}]))
        assert [s.rule_id for s in result.shortfalls] == ["BVX"] and text in result.shortfalls[0].reason, target
        assert not [e for e in result.ledger if e.config_rule_id == "BVX"], target

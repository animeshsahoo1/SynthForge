"""Pipeline mode: rules that cannot be applied are reported with a reason; nothing crashes or goes unseen."""
import copy
import itertools
import json

import pytest

from synthforge.planner import default_stages, make_pipeline_plan
from synthforge.runner import run
from synthforge.validate import validate
from packs_util import P03, SAMPLE, pack_config

NEXT = "01_schemas/event_pipeline/shipment_event.v2.canonical.json"
STREAM = "shipment_events"
KINDS = ["MISSING_BATCH", "VOLUME_SPIKE", "TIMESTAMP_GAP", "DISTRIBUTION_SHIFT", "DUPLICATE_RECORD",
         "LATE_OR_OUT_OF_ORDER_EVENT", "SCHEMA_DRIFT"]


def load(path):
    return json.loads((SAMPLE / path).read_text(encoding="utf-8"))


def p03(defects):
    config = copy.deepcopy(pack_config(P03).raw)
    config["defects"] = defects
    return load(config["schema"]["path"]), config


def rule(rule_id, defect_id, batch):
    if defect_id == "SCHEMA_DRIFT":
        return {"id": rule_id, "defect_id": defect_id, "target": {"from_batch": batch}, "params": {"to_schema": NEXT}}
    if defect_id in ("DUPLICATE_RECORD", "LATE_OR_OUT_OF_ORDER_EVENT"):
        return {"id": rule_id, "defect_id": defect_id, "target": {"to_batch": batch}, "count": 3}
    if defect_id == "DISTRIBUTION_SHIFT":
        return {"id": rule_id, "defect_id": defect_id, "target": {"batch": batch, "field": "weight_kg"},
                "params": {"mean": 24, "stddev": 2}}
    return {"id": rule_id, "defect_id": defect_id, "target": {"batch": batch}}


def plan(defects):
    schema, config = p03(defects)
    return make_pipeline_plan(schema, config, load(NEXT))


def reasons(result):
    return {s.rule_id: s.reason for s in result.shortfalls}


@pytest.fixture
def validated(tmp_path, monkeypatch):
    monkeypatch.setenv("SYNTHFORGE_SAMPLES", str(SAMPLE))

    def check(defects):
        schema, config = p03(defects)
        result = run(schema, config, tmp_path / "pack",
                     default_stages(validate=lambda root: validate(root, schema, config)), make_zip=False)
        summary = result.manifest["results"]["summary"]
        return summary["status"], summary["missed_defects"], summary["unexplained_findings"]

    return check


@pytest.mark.parametrize("first,second", list(itertools.combinations_with_replacement(KINDS, 2)))
def test_any_two_batch_defects_on_one_batch_give_a_pack_that_validates(validated, first, second):
    assert validated([rule("A", first, 6), rule("B", second, 6)]) == ("PASS", 0, 0)


@pytest.mark.parametrize("first,second", list(itertools.permutations(KINDS, 2)))
def test_any_two_batch_defects_on_neighbouring_batches_validate(validated, first, second):
    assert validated([rule("A", first, 6), rule("B", second, 7)]) == ("PASS", 0, 0)


@pytest.mark.parametrize("bad,text", [
    ({"defect_id": "NOT_A_DEFECT", "target": {}}, "not a defect in the catalog"),
    ({"defect_id": "MISSING_BATCH", "target": {"batch": 40}}, "not a batch of this stream (0..11)"),
    ({"defect_id": "VOLUME_SPIKE", "target": {}}, "target.batch is missing"),
    ({"defect_id": "VOLUME_SPIKE", "target": {"batch": -1}}, "not a batch of this stream"),
    ({"defect_id": "SCHEMA_DRIFT", "target": {}}, "target.from_batch is missing"),
    ({"defect_id": "TIMESTAMP_GAP", "target": {"batch": 0}}, "no batch before it"),
    ({"defect_id": "DISTRIBUTION_SHIFT", "target": {"batch": 3, "field": "nope"}}, "is not a field"),
    ({"defect_id": "DUPLICATE_RECORD", "target": {"to_batch": 4, "from_batches": [-3, 99]}}, "names no batch"),
    ({"defect_id": "INVALID_ENUM", "target": {"field": "event_type", "batches": [50]}}, "names no batch"),
    ({"defect_id": "DUPLICATE_KEY", "target": {"field": "event_id"}}, "not supported in a stream"),
])
def test_a_rule_that_cannot_be_applied_says_why(bad, text):
    result = plan([{"id": "X1", "count": 1, **bad}])
    assert text in reasons(result)["X1"]
    assert result.ledger == []  # the profile does not step in for a rule that was named and refused
    assert len(result.checkpoints) == 12


def test_the_missing_batch_wins_whatever_the_order():
    for order in itertools.permutations([rule("S", "VOLUME_SPIKE", 5), rule("M", "MISSING_BATCH", 5)]):
        result = plan(list(order))
        assert "never delivered" in reasons(result)["S"]
        assert [e.config_rule_id for e in result.ledger] == ["M"]


@pytest.mark.parametrize("defect_id", ["DUPLICATE_RECORD", "LATE_OR_OUT_OF_ORDER_EVENT"])
def test_delivery_without_to_batch_gets_a_later_batch(validated, defect_id):
    defects = [rule("M", "MISSING_BATCH", 5), {"id": "D", "defect_id": defect_id, "target": {}, "count": 4}]
    result = plan(defects)
    assert result.shortfalls == []
    assert sum(e.config_rule_id == "D" for e in result.ledger) == 4
    assert validated(defects) == ("PASS", 0, 0)


def test_a_chosen_batch_comes_after_the_named_sources():
    result = plan([{"id": "D", "defect_id": "LATE_OR_OUT_OF_ORDER_EVENT", "target": {"from_batches": [1, 2]},
                    "count": 4}])
    assert result.shortfalls == []
    landed = {int(e.record_position.split("hour=")[1][:2]) for e in result.ledger}
    assert len(landed) == 1 and landed.pop() >= 4


def test_a_re_delivery_after_the_drift_keeps_its_original_shape(validated):
    defects = [rule("S", "SCHEMA_DRIFT", 6), rule("D", "DUPLICATE_RECORD", 8)]
    result = plan(defects)
    copies = [e.row for e in result.ledger if e.config_rule_id == "D"]
    assert len(copies) == 3 and all("weight_kg" in row for row in copies)
    assert validated(defects) == ("PASS", 0, 0)

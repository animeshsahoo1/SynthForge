"""Pipeline mode: a spike, gap, shift, late event or outlier is planted only where a check will report it."""
import copy
import json
from collections import Counter

import pytest

from synthforge.defects.defects.batch import checks
from synthforge.planner import default_stages, make_pipeline_plan
from synthforge.runner import run
from synthforge.validate import validate
from packs_util import P03, SAMPLE, pack_config

ANOMALIES = ["VOLUME_SPIKE", "TIMESTAMP_GAP", "DISTRIBUTION_SHIFT"]


def load(path):
    return json.loads((SAMPLE / path).read_text(encoding="utf-8"))


def p03(defects=None, **changes):
    config = copy.deepcopy(pack_config(P03).raw)
    if defects is not None:
        config["defects"] = defects
    config.update(changes)
    return load(config["schema"]["path"]), config


def plan(config_pair):
    schema, config = config_pair
    return make_pipeline_plan(schema, config, load("01_schemas/event_pipeline/shipment_event.v2.canonical.json"))


def rule(defect_id, rule_id="X1", **extra):
    return {"id": rule_id, "defect_id": defect_id, "target": {}, **extra}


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


@pytest.mark.parametrize("defect_id", ANOMALIES)
def test_without_its_check_an_anomaly_is_refused_and_the_check_is_suggested(validated, defect_id):
    pair = p03([rule(defect_id)], anomaly_checks=[])
    result = plan(pair)
    assert result.ledger == [] and "anomaly_checks" in result.shortfalls[0].reason
    [suggested] = result.suggested_checks
    assert validated(pair) == ("PASS", 0, 0)
    # with the suggested check the same rule is planted and found
    pair = p03([rule(defect_id)], anomaly_checks=[suggested])
    assert [e.defect_id for e in plan(pair).ledger] == [defect_id]


@pytest.mark.parametrize("defect_id", ANOMALIES + ["MISSING_BATCH", "SCHEMA_DRIFT"])
@pytest.mark.parametrize("seed", [1, 2, 3])
def test_a_batch_rule_without_a_batch_gets_one(validated, defect_id, seed):
    pair = p03([rule(defect_id)], seed=seed)
    result = plan(pair)
    assert result.shortfalls == [] and result.ledger
    assert validated(pair) == ("PASS", 0, 0)


def test_all_batch_rules_without_batches_fit_together(validated):
    kinds = ANOMALIES + ["MISSING_BATCH", "SCHEMA_DRIFT", "DUPLICATE_RECORD", "LATE_OR_OUT_OF_ORDER_EVENT"]
    for seed in range(1, 7):
        result = plan(p03([rule(d, f"A{n}", count=3) for n, d in enumerate(kinds)], seed=seed))
        assert result.shortfalls == [], (seed, result.shortfalls)
        assert set(e.defect_id for e in result.ledger) == set(kinds)
    assert validated(p03([rule(d, f"A{n}", count=3) for n, d in enumerate(kinds)])) == ("PASS", 0, 0)


@pytest.mark.parametrize("factor", [3, 5, 8])
def test_a_spike_is_sized_from_the_volume_check(validated, factor):
    pair = p03([rule("VOLUME_SPIKE")], anomaly_checks=[{"check": "volume_profile", "factor": factor}])
    assert [e.defect_id for e in plan(pair).ledger] == ["VOLUME_SPIKE"]
    assert validated(pair) == ("PASS", 0, 0)


@pytest.mark.parametrize("limit", [20, 30, 45])  # clean P03 events already pause for up to about 17 minutes
def test_a_gap_is_sized_from_the_continuity_check(validated, limit):
    pair = p03([rule("TIMESTAMP_GAP")], anomaly_checks=[{"check": "timestamp_continuity", "max_gap_minutes": limit}])
    assert [e.defect_id for e in plan(pair).ledger] == ["TIMESTAMP_GAP"]
    assert validated(pair) == ("PASS", 0, 0)


@pytest.mark.parametrize("factor", [1.5, 2, 4])
def test_a_shift_is_sized_from_the_drift_check(validated, factor):
    check = {"check": "distribution_drift", "field": "weight_kg", "factor": factor, "min_values": 10}
    pair = p03([rule("DISTRIBUTION_SHIFT")], anomaly_checks=[check])
    assert [e.field for e in plan(pair).ledger] == ["weight_kg"]
    assert validated(pair) == ("PASS", 0, 0)


@pytest.mark.parametrize("bad,text", [
    ({"defect_id": "VOLUME_SPIKE", "target": {"batch": 3}, "params": {"multiplier": 2}}, "does not exceed"),
    ({"defect_id": "TIMESTAMP_GAP", "target": {"batch": 3}, "params": {"gap_minutes": 5}}, "within the 30"),
    ({"defect_id": "TIMESTAMP_GAP", "target": {"batch": 3}, "params": {"gap_minutes": 55}}, "leaves no room"),
    ({"defect_id": "DISTRIBUTION_SHIFT", "target": {"batch": 3, "field": "sequence_no"}}, "watches 'weight_kg'"),
    ({"defect_id": "DISTRIBUTION_SHIFT", "target": {"batch": 3}, "params": {"mean": 7}}, "cannot move far enough"),
])
def test_an_anomaly_too_small_to_find_is_refused(validated, bad, text):
    pair = p03([{"id": "X1", **bad}])
    result = plan(pair)
    assert result.ledger == [] and text in result.shortfalls[0].reason
    assert validated(pair) == ("PASS", 0, 0)


def test_a_median_based_anomaly_stays_the_minority(validated):
    spikes = [{"id": f"S{b}", "defect_id": "VOLUME_SPIKE", "target": {"batch": b}} for b in range(12)]
    result = plan(p03(spikes))
    assert len(result.ledger) == 5 and "at most 5" in result.shortfalls[0].reason
    assert validated(p03(spikes)) == ("PASS", 0, 0)


def test_late_events_need_the_allowed_lateness():
    pair = p03([rule("LATE_OR_OUT_OF_ORDER_EVENT", count=3)])
    del pair[1]["pipeline"]["allowed_lateness_minutes"]
    assert "allowed_lateness_minutes" in plan(pair).shortfalls[0].reason


def test_stream_outliers_are_planted_where_the_validator_checks_and_found(validated):
    pair = p03([{"id": "X1", "defect_id": "VALUE_OUTLIER", "target": {"field": "weight_kg"}, "count": 3}])
    assert plan(pair).ledger == [] and "add" in plan(pair).shortfalls[0].reason     # no outlier check in the config yet
    pair[1]["anomaly_checks"].append({"check": "outlier", "entity": "shipment_events", "field": "weight_kg", "k": 3})
    assert [e.defect_id for e in plan(pair).ledger] == ["VALUE_OUTLIER"] * 3
    assert validated(pair) == ("PASS", 0, 0)                  # the pipeline validator finds all three, nothing else


def test_switched_on_outliers_keep_off_the_shifted_batch(monkeypatch):
    monkeypatch.setattr(checks, "OUTLIERS_VALIDATED", True)
    pair = p03([{"id": "S", "defect_id": "DISTRIBUTION_SHIFT", "target": {"batch": 3}},
                {"id": "O", "defect_id": "VALUE_OUTLIER", "target": {"field": "weight_kg"}, "count": 30}])
    assert "add" in plan(pair).shortfalls[0].reason  # no outlier check yet in this config
    pair[1]["anomaly_checks"].append({"check": "outlier", "entity": "shipment_events", "field": "weight_kg", "k": 3})
    placed = [e for e in plan(pair).ledger if e.config_rule_id == "O"]
    assert placed and not [e for e in placed if "hour=03/" in e.record_position]


@pytest.mark.parametrize("name", ["anomaly_rich", "high_volume", "mixed_quality", "schema_drift", "negative", "boundary"])
def test_every_profile_alone_now_validates(validated, name):
    pair = p03([], profile=name)
    pair[1].pop("defects")
    assert validated(pair) == ("PASS", 0, 0)
    assert Counter(e.defect_id for e in plan(pair).ledger)["VALUE_OUTLIER"] == 0

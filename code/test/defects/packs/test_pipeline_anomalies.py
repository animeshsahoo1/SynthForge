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

    calls = []

    def check(pair):
        schema, config = pair
        calls.append(1)
        result = run(schema, config, tmp_path / f"pack{len(calls)}",
                     default_stages(validate=lambda root: validate(root, schema, config)), make_zip=False)
        summary = result.manifest["results"]["summary"]
        return summary["status"], summary["missed_defects"], summary["unexplained_findings"]

    return check


def test_without_its_check_an_anomaly_is_refused_and_the_check_is_suggested(validated):
    for defect_id in ANOMALIES:
        pair = p03([rule(defect_id)], anomaly_checks=[])
        result = plan(pair)
        assert result.ledger == [] and "anomaly_checks" in result.shortfalls[0].reason, defect_id
        [suggested] = result.suggested_checks
        assert validated(pair) == ("PASS", 0, 0), defect_id
        # with the suggested check the same rule is planted and found
        pair = p03([rule(defect_id)], anomaly_checks=[suggested])
        assert [e.defect_id for e in plan(pair).ledger] == [defect_id]


def test_a_batch_rule_without_a_batch_gets_one(validated):
    for defect_id in ANOMALIES + ["MISSING_BATCH", "SCHEMA_DRIFT"]:
        pair = p03([rule(defect_id)], seed=2)
        result = plan(pair)
        assert result.shortfalls == [] and result.ledger, defect_id
        assert validated(pair) == ("PASS", 0, 0), defect_id


def test_all_batch_rules_without_batches_fit_together(validated):
    kinds = ANOMALIES + ["MISSING_BATCH", "SCHEMA_DRIFT", "DUPLICATE_RECORD", "LATE_OR_OUT_OF_ORDER_EVENT"]
    for seed in range(1, 7):
        result = plan(p03([rule(d, f"A{n}", count=3) for n, d in enumerate(kinds)], seed=seed))
        assert result.shortfalls == [], (seed, result.shortfalls)
        assert set(e.defect_id for e in result.ledger) == set(kinds)
    assert validated(p03([rule(d, f"A{n}", count=3) for n, d in enumerate(kinds)])) == ("PASS", 0, 0)


def test_an_anomaly_is_sized_from_its_check(validated):
    """Spike from the volume check, gap from the continuity check (clean events pause up to ~17 min), shift from drift."""
    drift = {"check": "distribution_drift", "field": "weight_kg", "factor": 4, "min_values": 10}
    for defect_id, check in [("VOLUME_SPIKE", {"check": "volume_profile", "factor": 8}),
                             ("TIMESTAMP_GAP", {"check": "timestamp_continuity", "max_gap_minutes": 20}),
                             ("DISTRIBUTION_SHIFT", drift)]:
        pair = p03([rule(defect_id)], anomaly_checks=[check])
        assert [e.defect_id for e in plan(pair).ledger] == [defect_id]
        assert validated(pair) == ("PASS", 0, 0), defect_id
    assert [e.field for e in plan(pair).ledger] == ["weight_kg"]


TOO_SMALL = [
    ({"defect_id": "VOLUME_SPIKE", "target": {"batch": 3}, "params": {"multiplier": 2}}, "does not exceed"),
    ({"defect_id": "TIMESTAMP_GAP", "target": {"batch": 3}, "params": {"gap_minutes": 5}}, "within the 30"),
    ({"defect_id": "DISTRIBUTION_SHIFT", "target": {"batch": 3, "field": "sequence_no"}}, "watches 'weight_kg'"),
    ({"defect_id": "DISTRIBUTION_SHIFT", "target": {"batch": 3}, "params": {"mean": 7}}, "cannot move far enough"),
]


def test_an_anomaly_too_small_to_find_is_refused(validated):
    for bad, text in TOO_SMALL:
        pair = p03([{"id": "X1", **bad}])
        result = plan(pair)
        assert result.ledger == [] and text in result.shortfalls[0].reason, text
        assert validated(pair) == ("PASS", 0, 0), text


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


def test_every_profile_alone_now_validates(validated):
    for name in ["anomaly_rich", "schema_drift", "boundary"]:
        pair = p03([], profile=name)
        pair[1].pop("defects")
        assert validated(pair) == ("PASS", 0, 0), name
        assert Counter(e.defect_id for e in plan(pair).ledger)["VALUE_OUTLIER"] == 0, name

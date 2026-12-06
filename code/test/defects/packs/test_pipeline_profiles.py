"""Pipeline mode with only a profile: place what fits the stream, within the shares the config sets."""
import copy
import json
from collections import Counter

import pytest

from synthforge.planner import default_stages, make_pipeline_plan
from synthforge.runner import run
from synthforge.validate import validate
from packs_util import P03, SAMPLE, pack_config

NEXT = "01_schemas/event_pipeline/shipment_event.v2.canonical.json"
PROFILES = ["anomaly_rich", "schema_drift", "mixed_quality", "negative", "high_volume", "boundary", "valid"]


def load(path):
    return json.loads((SAMPLE / path).read_text(encoding="utf-8"))


def profile_only(name, mix=None, **pipeline):
    config = copy.deepcopy(pack_config(P03).raw)
    config.pop("defects")
    config["profile"] = name
    config["pipeline"].update(pipeline)
    if mix is not None:
        config["quality_mix"] = mix
    return load(config["schema"]["path"]), config


def plan(pair):
    return make_pipeline_plan(pair[0], pair[1], load(NEXT))


def placed(pair):
    return Counter(e.defect_id for e in plan(pair).ledger)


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


def test_every_profile_on_a_short_stream_validates(validated):
    for name in PROFILES:
        for batches in (2, 8):
            assert validated(profile_only(name, batches=batches)) == ("PASS", 0, 0), (name, batches)


def test_short_streams_still_get_batch_defects():
    """Five batches get the batch defects; eight also get the missing batch."""
    found = placed(profile_only("anomaly_rich", batches=5))
    assert {"MISSING_BATCH", "VOLUME_SPIKE", "TIMESTAMP_GAP", "DISTRIBUTION_SHIFT", "DUPLICATE_RECORD",
            "LATE_OR_OUT_OF_ORDER_EVENT"} <= set(found)
    assert placed(profile_only("anomaly_rich", batches=8))["MISSING_BATCH"] == 1
    # the schema_drift profile drifts although its bad share is zero
    assert placed(profile_only("schema_drift"))["SCHEMA_DRIFT"] > 0


def test_the_configs_bad_share_sizes_re_deliveries_and_late_events():
    small, large = (placed(profile_only("anomaly_rich", {"dataset": {"bad_pct": pct}})) for pct in (2, 10))
    for defect in ("DUPLICATE_RECORD", "LATE_OR_OUT_OF_ORDER_EVENT"):
        assert small[defect] < large[defect] == 24  # half of 10% of 480 events each
    entity = placed(profile_only("anomaly_rich", {"dataset": {"bad_pct": 2},
                                                  "entities": {"shipment_events": {"bad_pct": 10}}}))
    assert entity["DUPLICATE_RECORD"] == 24


def test_a_zero_share_in_the_config_switches_them_off(validated):
    pair = profile_only("anomaly_rich", {"dataset": {"bad_pct": 0, "anomaly_pct": 0}})
    result = plan(pair)
    assert result.ledger == [] and all("0" in s.reason or "outlier" in s.reason for s in result.shortfalls)
    assert validated(pair) == ("PASS", 0, 0)


def test_the_negative_profile_places_a_malformed_event_time(validated):
    pair = profile_only("negative")
    result = plan(pair)
    assert [e.field for e in result.ledger if e.defect_id == "MALFORMED_DATE"][:1] == ["event_time"]
    assert validated(pair) == ("PASS", 0, 0)


def test_a_stream_too_sparse_for_its_continuity_check_is_warned_about():
    result = plan(profile_only("valid", events_per_batch=3))
    assert any(s.rule_id == "CHECK" and "already pause" in s.reason for s in result.shortfalls)
    assert not any(s.rule_id == "CHECK" for s in plan(profile_only("valid")).shortfalls)

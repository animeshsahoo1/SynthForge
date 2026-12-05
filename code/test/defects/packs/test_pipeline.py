from collections import Counter

import pytest

from synthforge.defects.adapters.config import parse_config
from synthforge.defects.adapters.events import EventFactory
from synthforge.defects.adapters.schema import load_schema
from synthforge.defects.ledger import read_ledger, write_ledger
from synthforge.defects.providers import pipeline
from helpers import catalog
from stream_oracle import expected, findings
from packs_util import P03, SAMPLE, pack_config, pack_dir, pack_schema, profile


def run(seed=None, config=None, with_next=True):
    schema = pack_schema(P03)
    config = config or pack_config(P03)
    if seed is not None:
        config.seed = seed
    factory = EventFactory(schema, config)
    drift = next((d for d in config.defects if d.defect_id == "SCHEMA_DRIFT"), None)
    next_schema = load_schema(SAMPLE / drift.params["to_schema"]) if drift and with_next else None
    return schema, factory, pipeline.run(schema, config, catalog(), factory.events(), profile(config.profile),
                                         new_event=factory.extra, next_schema=next_schema, pack_id=P03)


def test_clean_stream_has_no_findings():
    config = pack_config(P03)
    config.defects, config.profile = [], "valid"
    schema, _, result = run(config=config)
    assert result.ledger == [] and findings(schema, result) == Counter()


def test_p03_ledger_matches_the_sample():
    _, _, result = run()
    assert result.shortfalls == []
    sample = read_ledger(pack_dir(P03) / "output" / "anomaly_ledger.csv")

    def shape(ledger):
        return Counter((e.config_rule_id, e.case_class, e.defect_id, e.field, e.expected_check) for e in ledger
                       if e.defect_id != "SCHEMA_DRIFT")

    assert shape(result.ledger) == shape(sample)
    drifted = [e for e in result.ledger if e.defect_id == "SCHEMA_DRIFT"]
    last_two = [c["record_count"] for c in result.checkpoints[-2:]]
    assert len(drifted) == sum(last_two)  # every record from batch 10 on (80 in the sample's data)
    assert drifted[0].notes == next(e for e in sample if e.defect_id == "SCHEMA_DRIFT").notes


def test_p03_delivery_log():
    _, _, result = run()
    ids = [c["checkpoint_id"] for c in result.checkpoints]
    assert len(ids) == 11 and "CP-000106" not in ids and ids[0] == "CP-000101"
    spike = next(c for c in result.checkpoints if c["checkpoint_id"] == "CP-000108")
    assert spike["file"] == "shipment_events/ingest_date=2026-11-24/hour=07/part-00000.jsonl"
    assert spike["record_count"] > 130
    for rows in result.partitions.values():
        arrivals = [r["ingest_time"] for r in rows]
        assert arrivals == sorted(arrivals)


@pytest.mark.parametrize("seed", [None, 1, 2, 3, 4])
def test_stream_reconciles(seed):
    schema, _, result = run(seed)
    want, got = expected(result.ledger), findings(schema, result)
    assert got == want, (want - got, got - want)


@pytest.mark.parametrize("name", ["anomaly_rich", "schema_drift", "mixed_quality", "negative", "high_volume", "valid",
                                  "boundary", "custom", "sparse"])
@pytest.mark.parametrize("seed", [5, 6, 7])
def test_profile_only_stream(name, seed):
    raw = dict(pack_config(P03).raw)
    raw.update(profile=name, defects=[], seed=seed)
    schema, _, result = run(config=parse_config(raw))
    want, got = expected(result.ledger), findings(schema, result)
    if name not in ("valid", "sparse", "custom"):  # these three suggest no defects: valid data (custom is an empty template)
        assert result.ledger
    # outliers are statistical flags the stream checker does not compute
    want = Counter({k: v for k, v in want.items() if k[1] != "outlier"})
    assert got == want, (want - got, got - want)


def test_deterministic(tmp_path):
    first, second = run()[2], run()[2]
    write_ledger(tmp_path / "a.csv", first.ledger)
    write_ledger(tmp_path / "b.csv", second.ledger)
    assert (tmp_path / "a.csv").read_bytes() == (tmp_path / "b.csv").read_bytes()
    assert first.partitions == second.partitions and first.checkpoints == second.checkpoints


@pytest.mark.parametrize("seed", [5, 6, 7])
def test_boundary_profile_leaves_the_event_time_alone(seed):
    """A value on event_time changes how late an event looks, so no defect or boundary value may target it."""
    raw = dict(pack_config(P03).raw)
    raw.update(profile="boundary", defects=[], seed=seed)
    _, _, result = run(config=parse_config(raw))
    assert result.ledger and not [e for e in result.ledger if e.field == "event_time"]


def test_events_carry_the_delivery_tags():
    """Every delivered event has _batch (its batch index), _position (its line in the partition file) and an _row_id equal
    to the ledger's file:line, unique across the stream. Nothing of the generator's tags is left."""
    _, _, result = run()
    batch_of = {log["file"]: int(log["checkpoint_id"].split("-")[1]) - 101 for log in result.checkpoints}
    ids = []
    for path, rows in result.partitions.items():
        for line, row in enumerate(rows, 1):
            assert (row["_batch"], row["_position"], row["_row_id"]) == (batch_of[path], line, f"{path}:{line}")
            ids.append(row["_row_id"])
    assert len(ids) == len(set(ids))


@pytest.mark.parametrize("seed", range(1, 25))
def test_a_timestamp_gap_is_never_next_to_a_missing_batch(seed):
    """Auto-placed batch defects: a gap beside a missing batch would be indistinguishable from it (seed 7 hit this)."""
    raw = dict(pack_config(P03).raw)
    raw.update(profile="anomaly_rich", defects=[], seed=seed)
    _, _, result = run(config=parse_config(raw))
    batch = lambda e: int(e.record_ref.split("-")[1]) - 101
    missing = {batch(e) for e in result.ledger if e.defect_id == "MISSING_BATCH"}
    gaps = {batch(e) for e in result.ledger if e.defect_id == "TIMESTAMP_GAP"}
    assert not any(abs(m - g) <= 1 for m in missing for g in gaps)

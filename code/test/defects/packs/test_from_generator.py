"""Pipeline and API modes fed by module 1's generator instead of the engine's stand-ins, held to the same checkers."""
import json
from collections import Counter

import pytest

from synthforge.defects.ledger import read_ledger
from synthforge.defects.adapters.schema import load_schema
from synthforge.planner import make_api_plan, make_pipeline_plan
from oracle import findings as table_findings
from stream_oracle import expected, findings
from packs_util import P03, P04, SAMPLE, pack_config, pack_dir, pack_schema


def load(path):
    return json.loads((SAMPLE / path).read_text(encoding="utf-8"))


def pipeline(seed=None, **changes):
    raw = pack_config(P03).raw.copy()
    raw.update(changes)
    if seed is not None:
        raw["seed"] = seed
    schema = load(pack_config(P03).raw["schema"]["path"])
    drift = next((d for d in raw.get("defects", []) if d.get("defect_id") == "SCHEMA_DRIFT" and "to_schema" in d.get("params", {})), None)
    nxt = load(drift["params"]["to_schema"]) if drift else None
    return make_pipeline_plan(schema, raw, next_schema=nxt)


def api(seed=None):
    raw = pack_config(P04).raw.copy()
    if seed is not None:
        raw["seed"] = seed
    return make_api_plan(load(raw["schema"]["path"]), raw)


# ---- pipeline ------------------------------------------------------------------------------------------------

def test_p03_from_the_generator_matches_the_organisers_sample():
    """With module 1's events the stream has the sample's size: every defect lands and the ledger has the sample's 105 rows."""
    result = pipeline()
    assert result.shortfalls == []
    sample = read_ledger(pack_dir(P03) / "output" / "anomaly_ledger.csv")
    assert len(sample) == 105
    # Schema drift marks every event after the drift, so its rows follow the batch sizes, which differ from the sample's.
    other = lambda ledger: Counter(e.defect_id for e in ledger if e.defect_id != "SCHEMA_DRIFT")
    assert other(result.ledger) == other(sample)
    assert {e.defect_id for e in result.ledger} == {e.defect_id for e in sample}


@pytest.mark.parametrize("seed", [None, 1, 2, 3, 4])
def test_generated_stream_reconciles_with_the_checker(seed):
    """Every ledger row is found by the independent stream checker at its place, and nothing else is."""
    result = pipeline(seed)
    schema = pack_schema(P03)
    want, got = expected(result.ledger), findings(schema, result)
    assert got == want, (want - got, got - want)


def test_clean_generated_stream_has_no_findings():
    """No defects: the generator's events are a clean stream (in window, arrivals in order, nothing late)."""
    result = pipeline(profile="valid", defects=[], quality_mix={})
    assert result.ledger == [] and findings(pack_schema(P03), result) == Counter()


@pytest.mark.parametrize("name", ["anomaly_rich", "boundary", "custom", "mixed_quality", "negative", "valid"])
def test_profile_only_stream_from_the_generator(name):
    """A config that only names a profile (no defects list) also reconciles on generated events."""
    result = pipeline(5, profile=name, defects=[])
    want = Counter({k: v for k, v in expected(result.ledger).items() if k[1] != "outlier"})
    assert findings(pack_schema(P03), result) == want


# ---- API ---------------------------------------------------------------------------------------------------------

def test_p04_from_the_generator_matches_the_organisers_sample():
    """Generated bodies give the sample's counts: 32 cases, 17 invalid, 17 ledger rows, nothing undelivered."""
    result = api()
    assert result.shortfalls == []
    assert len(result.cases) == 32 and len(result.ledger) == 17
    assert Counter(c["case_class"] for c in result.cases) == {"valid": 15, "invalid": 17}


@pytest.mark.parametrize("seed", [None, 1, 2, 3, 4, 5])
def test_every_generated_case_fails_exactly_as_expected(seed):
    """The checker finds on each body exactly the failures the case promises: none for a valid case."""
    result = api(seed)
    schema = pack_schema(P04)
    for case in result.cases:
        rows = {e.name: [] for e in schema.entities}
        rows[case["entity"]] = [case["body"]]
        found = [check for _, _, check in table_findings(schema, rows)]
        wanted = [e.split(":", 1)[1] for e in case["expected_errors"].split(";") if e]
        assert found == wanted, case["case_id"]

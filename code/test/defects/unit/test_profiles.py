"""Every profile, with no defects[] in the config, on the sample schemas."""
from collections import Counter

import pytest

from synthforge.defects import engine
from synthforge.defects.adapters.config import parse_config
from helpers import catalog
from oracle import findings
from packs_util import P01, P05, SAMPLE, clean_rows, pack_schema, profile

PROFILES = sorted(p.stem for p in (SAMPLE / "02_generation_config" / "profiles").glob("*.json"))


def run(pack, name, seed=11):
    schema = pack_schema(pack)
    config = parse_config({"config_id": f"auto-{name}", "seed": seed, "profile": name})
    rows = clean_rows(pack)
    if pack == P05:
        rows = clean_rows(P05)
    plan = engine.make_plan(schema, config, catalog(), rows, profile(name))
    return schema, engine.inject(schema, config, catalog(), rows, plan)


@pytest.mark.parametrize("pack", [P01, P05])
@pytest.mark.parametrize("name", PROFILES)
@pytest.mark.parametrize("seed", [11, 12, 13])
def test_profile_reconciles(pack, name, seed):
    schema, result = run(pack, name, seed)
    want = Counter((e.entity, int(e.record_position) - 1, e.expected_check) for e in result.ledger
                   if e.expected_check not in ("none", "outlier"))
    got = Counter(findings(schema, result.rows))
    assert got == want, (want - got, got - want)


@pytest.mark.parametrize("pack,name,classes", [
    (P01, "mixed_quality", {"bad", "anomaly"}), (P01, "negative", {"bad"}), (P05, "boundary", {"bad", "boundary_valid"}),
    (P01, "high_volume", {"bad"}), (P01, "valid", set()), (P01, "sparse", set()), (P01, "custom", set()),
])
def test_profiles_inject_the_expected_classes(pack, name, classes):
    _, result = run(pack, name)
    assert {e.case_class for e in result.ledger} == classes


def test_bad_share_follows_the_profile():
    _, result = run(P01, "negative")
    for mix in result.report["quality_mix"]:
        assert mix["allocated_bad_rows"] == round(mix["base_rows"] * 0.6 + 1e-9), mix["entity"]


def test_unsupported_suggestions_are_reported():
    _, result = run(P01, "schema_drift")
    assert result.ledger == []
    assert [s["defect_id"] for s in result.report["shortfalls"]] == ["SCHEMA_DRIFT"]

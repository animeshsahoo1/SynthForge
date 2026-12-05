import json

import pytest

from synthforge.defects.adapters.config import parse_config
from synthforge.defects.catalog import load_catalog
from synthforge.defects.planner.allocate import allocate, share
from synthforge.defects.planner.precedence import budget, resolve
from packs_util import P01, P02, P03, P04, P05, SAMPLE, clean_rows, pack_config, pack_dir, pack_schema, profile


def catalog():
    return load_catalog(SAMPLE / "02_generation_config" / "defect_catalog.json")


def expected(pack):
    return json.loads((pack_dir(pack) / "expected_results.json").read_text(encoding="utf-8"))


def run(pack, rows=None):
    config = pack_config(pack)
    return allocate(pack_schema(pack), config, profile(config.profile), catalog(),
                    clean_rows(pack) if rows is None else rows)


def table(items):
    return {a["id"]: (a["entity"], a["class"], a["requested_rows"], a["how"]) for a in items}


def ours(result):
    return {a.id: (a.entity, a.case_class, a.requested_rows, a.how) for a in result.allocations}


@pytest.mark.parametrize("pack", [P02, P05])
def test_allocation_matches_expected_results(pack):
    result = run(pack)
    assert ours(result) == table(expected(pack)["defect_allocation"])
    assert not result.shortfalls


@pytest.mark.parametrize("pack", [P02, P05])
def test_quality_mix_matches_expected_results(pack):
    result = {m["entity"]: m for m in run(pack).quality_mix}
    for want in expected(pack)["quality_mix"]:
        got = result[want["entity"]]
        assert got["requested_bad_pct"] == want["requested_bad_pct"]
        assert got["requested_anomaly_pct"] == want["requested_anomaly_pct"]
        assert got["allocated_bad_rows"] == want["generated_bad_rows"]
        assert got["allocated_anomaly_rows"] == want["generated_anomaly_rows"]
        assert got["allocated_boundary_rows"] == want["boundary_valid_rows"]


def test_api_pack_counts_are_all_explicit():
    got = ours(run(P04, rows={}))
    assert got == table(expected(P04)["defect_allocation"])


def test_pipeline_row_counts():
    got = ours(run(P03, rows={}))
    for want in expected(P03)["defect_allocation"]:
        if want["how"] == "count":
            assert got[want["id"]][2:] == (want["requested_rows"], "count")


def test_valid_profile_allocates_nothing():
    assert run(P01).allocations == []


def test_rounding_and_shares():
    assert [budget(6, 8), budget(80, 12), budget(193, 8), budget(193, 2)] == [0, 10, 15, 4]
    assert budget(5, 10) == 1  # 0.5 rounds up
    assert share(6, [1, 1, 1, 1, 1]) == [2, 1, 1, 1, 1]
    assert share(9, [2, 1, 1]) == [5, 2, 2]


def test_precedence_and_validation():
    mix = {"dataset": {"bad_pct": 8}, "entities": {"orders": {"bad_pct": 12}}}
    prof = {"quality_mix": {"bad_pct": 1, "anomaly_pct": 2}}
    assert resolve(mix, prof, "orders", "bad") == (12, "entity")
    assert resolve(mix, prof, "x", "bad") == (8, "dataset")
    assert resolve(mix, prof, "x", "anomaly") == (2, "profile")
    assert resolve({}, {"quality_mix": {"bad_pct": "<0-100>"}}, "x", "bad") == (0, "default")
    with pytest.raises(ValueError):
        resolve({"dataset": {"bad_pct": 120}}, {}, "x", "bad")


def test_field_level_percentage_gets_its_own_budget():
    raw = dict(pack_config(P02).raw)
    raw["quality_mix"] = {"fields": {"customers.full_name": {"bad_pct": 10}}}
    raw["defects"] = [{"id": "F1", "defect_id": "NULL_VALUE",
                       "target": {"entity": "customers", "field": "full_name"}, "weight": 1}]
    result = allocate(pack_schema(P02), parse_config(raw), {}, catalog(), clean_rows(P02))
    assert result.by_id("F1").requested_rows == 4

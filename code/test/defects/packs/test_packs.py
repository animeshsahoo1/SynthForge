"""Full runs on the sample packs: counts and behaviour must match; exact rows may differ (FAQ Q9)."""
import json
import sys
from collections import Counter
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[4] / "scripts"))

from run_defect_pack import run  # noqa: E402

from synthforge.defects.ledger import read_ledger  # noqa: E402
from oracle import findings, outliers  # noqa: E402
from packs_util import P01, P02, P05, clean_rows, pack_dir, pack_schema  # noqa: E402


def expected(pack):
    return json.loads((pack_dir(pack) / "expected_results.json").read_text(encoding="utf-8"))


def shape(ledger):
    return Counter((e.config_rule_id, e.case_class, e.defect_id, e.entity, e.expected_check) for e in ledger)


def reconcile(pack, result):
    """(missed, unexplained) between the oracle's findings on the output rows and the ledger."""
    schema = pack_schema(pack)
    want = Counter((e.entity, int(e.record_position) - 1, e.expected_check) for e in result.ledger
                   if e.expected_check not in ("none", "outlier"))
    got = Counter(findings(schema, result.rows))
    return want - got, got - want


def test_p01_valid_profile_changes_nothing(tmp_path):
    result = run(P01, out=tmp_path)
    assert result.ledger == [] and result.rows == clean_rows(P01)
    assert (tmp_path / "anomaly_ledger.csv").read_text(encoding="utf-8").startswith("ledger_id,")
    assert findings(pack_schema(P01), result.rows) == []


@pytest.mark.parametrize("pack", [P02, P05])
def test_pack_matches_sample(pack, tmp_path):
    result = run(pack, out=tmp_path)
    sample = read_ledger(pack_dir(pack) / "output" / "anomaly_ledger.csv")
    assert result.report["shortfalls"] == []
    assert shape(result.ledger) == shape(sample)
    assert result.report["record_counts"] == expected(pack)["record_counts"]
    assert result.report["expected_failures_by_check"] == expected(pack)["expected_failures_by_check"]
    got = {m["entity"]: m for m in result.report["quality_mix"]}
    for want in expected(pack)["quality_mix"]:
        mine = got[want["entity"]]
        assert (mine["bad_rows"], mine["anomaly_rows"], mine["boundary_rows"], mine["valid_records"]) == (
            want["generated_bad_rows"], want["generated_anomaly_rows"], want["boundary_valid_rows"],
            want["expected_valid_records"]), want["entity"]


@pytest.mark.parametrize("pack", [P02, P05])
@pytest.mark.parametrize("seed", [None, 1, 2, 3, 42])
def test_ledger_reconciles_for_several_seeds(pack, seed, tmp_path):
    result = run(pack, seed=seed, out=tmp_path)
    missed, unexplained = reconcile(pack, result)
    assert not missed and not unexplained, (missed, unexplained)
    assert result.report["shortfalls"] == []


def test_p02_outliers_are_exactly_the_anomaly_rows(tmp_path):
    result = run(P02, out=tmp_path)
    broken = {i for entity, i, _ in findings(pack_schema(P02), result.rows) if entity == "order_items"}
    flagged = set(outliers(result.rows, "order_items", "quantity")) - broken
    assert flagged == {int(e.record_position) - 1 for e in result.ledger if e.expected_check == "outlier"}


@pytest.mark.parametrize("pack", [P02, P05])
def test_two_runs_are_byte_identical_and_input_untouched(pack, tmp_path):
    run(pack, out=tmp_path / "a")
    run(pack, out=tmp_path / "b")
    for name in ("anomaly_ledger.csv", "report.json", "rows.json"):
        assert (tmp_path / "a" / name).read_bytes() == (tmp_path / "b" / name).read_bytes()

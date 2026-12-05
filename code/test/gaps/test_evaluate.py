"""Gap D: the evaluation report (synthforge.report.evaluate, scripts/evaluate.py, docs/EVALUATION.md)."""

from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest

from synthforge.report import evaluate as ev
from synthforge.report import scorer
from synthforge.runner.modes import _applied_rules

ROOT = Path(__file__).resolve().parents[3]
CONFIGS = sorted((ROOT / "samples/configs").glob("*.json"))


@pytest.fixture(scope="module")
def results():
    return ev.evaluate(CONFIGS, ROOT)


def test_all_four_pass_every_measure(results):
    assert [r["config"] for r in results] == [p.name for p in CONFIGS]
    for r in results:
        assert ev.passed(r), r["config"]
        assert r["schema_conformance"]["rate"] == 1.0 and r["reproducible"]
        assert r["anomaly_accuracy"]["recall"] == r["anomaly_accuracy"]["precision"] == 1.0
        assert r["formats"]["parsed_ok"] == r["formats"]["files"] > 0


def test_measures_are_real_numbers(results):
    by = {r["mode"] + ":" + r["config"].split("_")[0]: r for r in results}
    etl, pipe = by["dataset:etl"], by["pipeline:pipeline"]
    assert {x["child"] for x in etl["referential_integrity"]} >= {"library_cards", "loans"}
    assert sum(x["planted"] for x in etl["referential_integrity"] if x["relationship"] == "REL3") == 2
    assert pipe["anomaly_accuracy"]["batch_level_defects"] == 4      # missing batch, spike, shift, gap
    assert 0 < etl["coverage"]["coverage_pct"] < 100 and "coverage" not in pipe
    assert set(etl["formats"]["formats"]) >= {"csv", "json", "jsonl", "sql_insert", "xlsx", "xml"}


def test_committed_report_is_current(results):
    assert (ROOT / "docs/EVALUATION.md").read_text() == ev.to_markdown(results) + "\n"


@pytest.mark.parametrize("damage", [
    lambda r: r["validator"].update(status="FAIL"),
    lambda r: r["schema_conformance"].update(rate=0.99),
    lambda r: r["quality_mix"].update(rules_short=["D01"]),
    lambda r: r["quality_mix"].update(validity_match=False),
    lambda r: r["anomaly_accuracy"].update(recall=0.9),
    lambda r: r["anomaly_accuracy"].update(precision=0.9),
    lambda r: r["anomaly_accuracy"].update(wrong_check_name=1),
    lambda r: r["formats"].update(parsed_ok=0),
    lambda r: r["formats"].update(problems=["csv and json differ"]),
    lambda r: r.update(reproducible=False),
    lambda r: r["referential_integrity"].append({"relationship": "X", "child": "c", "planted": 1, "found": 0,
                                                 "match": False}),
])
def test_any_damaged_measure_fails(results, damage):
    r = copy.deepcopy(results[0])
    damage(r)
    assert not ev.passed(r)
    assert "| FAIL |" in ev.to_markdown([r])


def test_evaluator_catches_a_shortfall_the_validator_cannot(tmp_path):
    """MISSING_FIELD cannot happen in CSV: the engine makes 0 rows, the validator still passes (nothing planted
    to miss), but the evaluator reports requested 2 vs actual 0."""
    cfg = json.loads((ROOT / "samples/configs/pipeline_greenhouse_readings.json").read_text())
    cfg["outputs"] = {"formats": ["jsonl", "csv"]}
    path = tmp_path / "short.json"
    path.write_text(json.dumps(cfg))
    r = ev.evaluate_config(path, tmp_path / "w", ROOT)
    assert r["validator"]["status"] == "PASS"
    assert r["quality_mix"]["rules_short"] == ["S11"] and not ev.passed(r)


def test_cli_exit_codes(tmp_path):
    md, js = tmp_path / "e.md", tmp_path / "e.json"
    assert ev.main([str(CONFIGS[0]), "--root", str(ROOT), "--md", str(md), "--json", str(js)]) == 0
    assert md.read_text().startswith("# SynthForge evaluation") and len(json.loads(js.read_text())) == 1
    cfg = json.loads((ROOT / "samples/configs/pipeline_greenhouse_readings.json").read_text())
    cfg["outputs"] = {"formats": ["jsonl", "csv"]}
    bad = tmp_path / "bad.json"
    bad.write_text(json.dumps(cfg))
    assert ev.main([str(bad), "--root", str(ROOT), "--md", str(md)]) == 1


# ---------------------------------------------------------------- scorer matching fixes

def test_scorer_matches_api_case_ids_and_pipeline_lines_by_ref():
    ledger = [{"ledger_id": "L1", "defect_id": "X", "entity": "req", "case_class": "bad", "record_ref": "API-001",
               "record_position": "API-001", "field": "a", "expected_check": "type"},
              {"ledger_id": "L2", "defect_id": "Y", "entity": "ev", "case_class": "bad", "record_ref": "u-1",
               "record_position": "ev/part-0.jsonl:10", "field": "", "expected_check": "duplicate_record"},
              {"ledger_id": "L3", "defect_id": "Z", "entity": "ev", "case_class": "bad", "record_ref": "CP-7",
               "record_position": "", "field": "", "expected_check": "checkpoint_continuity"}]
    found = [{"entity": "req", "record_ref": "API-001", "record_position": 1, "check": "type", "field": "a"},
             {"entity": "ev", "record_ref": "u-1", "record_position": 10, "check": "duplicate_record"},
             {"entity": "ev", "record_ref": "CP-7", "record_position": 0, "check": "checkpoint_continuity"}]
    s = scorer.score(ledger, found)
    assert (s["recall"], s["precision"], s["false_alarms"]) == (1.0, 1.0, 0)
    assert scorer.score(ledger, [dict(found[0], record_ref="API-002")])["caught"] == 0


def test_scorer_numeric_position_still_wins_over_ref():
    row = {"ledger_id": "L1", "defect_id": "X", "entity": "t", "case_class": "bad", "record_ref": "K1",
           "record_position": "5", "field": "f", "expected_check": "range"}
    assert scorer.score([row], [{"entity": "t", "record_ref": "K1", "record_position": 6, "check": "range"}])["caught"] == 0


def test_scorer_rule_finding_matches_on_rule_not_field():
    row = {"ledger_id": "L1", "defect_id": "INCONSISTENT_FIELD_COMBINATION", "entity": "t", "case_class": "bad",
           "record_ref": "", "record_position": "3", "field": "confirmed_at", "expected_check": "rule:R05"}
    assert scorer.score([row], [{"entity": "t", "record_position": 3, "check": "rule:R05", "field": "status"}])["caught"] == 1
    assert scorer.score([row], [{"entity": "t", "record_position": 3, "check": "rule:R04", "field": "status"}])["caught"] == 0


def test_api_and_pipeline_applied_rules_have_requested_and_actual():
    cfg = {"defects": [{"id": "A", "defect_id": "MISSING_FIELD", "target": {"entity": "e", "field": "x"}, "count": 2},
                       {"id": "B", "defect_id": "VOLUME_SPIKE", "target": {"entity": "e", "batch": 7}}]}
    ledger = [{"config_rule_id": "A", "entity": "e", "case_class": "bad"},
              {"config_rule_id": "B", "entity": "e", "case_class": "anomaly"}]
    a, b = _applied_rules(cfg, ledger)
    assert (a["requested_rows"], a["actual_rows"], a["how"], a["class"]) == (2, 1, "count", "bad")
    assert (b["requested_rows"], b["actual_rows"], b["class"]) == (1, 1, "anomaly")
    assert b["how"] == "batch target {'batch': 7}"


def test_conformance_counts_unexplained_rows_once():
    ledger = [{"entity": "t", "record_position": "1"}, {"entity": "t", "record_position": "1"},
              {"entity": "t", "record_position": ""}]
    assert ev._conformance(10, ledger, []) == (9, 0, 1.0)
    two_on_one_row = [{"entity": "t", "record_position": 4}, {"entity": "t", "record_position": 4},
                      {"entity": "t", "record_position": 7}]
    assert ev._conformance(10, ledger, two_on_one_row) == (9, 2, 0.7778)
    assert ev._conformance(0, [], []) == (0, 0, 1.0)


def test_ri_mismatch_is_reported():
    report = {"referential_integrity": [
        {"relationship_id": "R1", "parent": "p", "child": "c", "violations_found": 1},
        {"relationship_id": "R2", "parent": "q", "child": "c", "violations_found": 1},
        {"relationship_id": "R3", "parent": "p", "child": "d", "violations_found": 0}]}
    ledger = [{"entity": "c", "expected_check": "referential_integrity"}] * 2 + \
             [{"entity": "d", "expected_check": "referential_integrity"}]
    got = {x["relationship"]: x["match"] for x in ev._ri(report, ledger)}
    assert got == {"R1": True, "R2": True, "R3": False}       # c: 1+1 found = 2 planted; d: 0 found, 1 planted

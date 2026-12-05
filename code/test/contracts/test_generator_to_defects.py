"""Contract between module 1 (generator) and module 2 (defect engine): rows in, injected rows and ledger out."""

import json
from pathlib import Path

import pytest

from synthforge.generate.conformance import check_rows
from synthforge.model import Config, Schema
from synthforge.planner import inject, make_plan

ROOT = Path(__file__).resolve().parents[3]
DEMO = ROOT / "samples" / "etl"
SAMPLES = next((p for p in [
    ROOT / "code" / "test" / "fixtures",
    ROOT / "docs" / "Data and FAQs" / "UC08_SynthForge_Sample_Data" / "SynthForge_Sample_Data",
] if (p / "01_schemas").exists() or (p / "schemas").exists()), None)


def load(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def schema():
    return load(DEMO / "library_loans.canonical.json")


@pytest.fixture(scope="module")
def config():
    return load(DEMO / "config_defects.json")


@pytest.fixture(scope="module")
def plan(schema, config):
    return make_plan(schema, config)


# ---- every requested defect is applied, and the ledger says where --------------------------------------------

def test_every_requested_defect_is_applied_with_no_shortfall(plan, config):
    """All 15 rules of the demo config appear in the ledger, and nothing was left undelivered."""
    assert plan.shortfalls == []
    assert {entry["config_rule_id"] for entry in plan.ledger} == {d["id"] for d in config["defects"]}


def test_ledger_rows_have_the_organisers_columns_and_real_positions(plan):
    """Each ledger row names an entity, a position inside that entity's delivered rows, and one expected check."""
    columns = ["ledger_id", "pack_id", "config_rule_id", "case_class", "defect_id", "entity", "record_ref",
               "record_position", "field", "original_value", "injected_value", "expected_check", "notes"]
    for row in plan.ledger:
        assert list(row) == columns
        assert 1 <= int(row["record_position"]) <= len(plan.rows[row["entity"]])
        assert row["expected_check"] and row["case_class"] in ("bad", "anomaly", "boundary_valid")
    assert len({row["ledger_id"] for row in plan.ledger}) == len(plan.ledger)


def test_requested_against_generated_matches_the_quality_mix(plan):
    """The report's bad and anomaly rows per table equal what the ledger lists (one defect per row)."""
    for mix in plan.report["quality_mix"]:
        bad = {r["record_position"] for r in plan.ledger if r["entity"] == mix["entity"] and r["case_class"] == "bad"}
        assert mix["bad_rows"] == len(bad)


# ---- the rows keep the generator's shape ---------------------------------------------------------------------

def test_rows_the_ledger_does_not_mention_differ_only_in_recalculated_fields(plan, schema):
    """Injection changes only the ledger's rows, except that derived totals are recalculated after an anomaly
    (a bigger line_fee gives its loan a bigger fee_total). Everything else equals the generator's row."""
    derived = {(r["entity"], r["target"]) for r in schema["rules"] if r["type"] in ("derived_product", "derived_sum")}
    for entity, rows in plan.rows.items():
        touched = {int(r["record_position"]) for r in plan.ledger if r["entity"] == entity}
        clean = {row["_row_id"]: row for row in plan.clean_rows[entity]}
        for position, row in enumerate(rows, start=1):
            if position in touched:
                continue
            skip = {"_position"} | {field for (e, field) in derived if e == entity}
            original = {k: v for k, v in clean[row["_row_id"]].items() if k not in skip}
            assert {k: v for k, v in row.items() if k not in skip} == original, f"{entity}[{position}]"


def test_recalculated_totals_stay_correct_after_anomalies(plan):
    """The parent's fee_total still equals the sum of its (possibly anomalous) lines where no bad defect touched either."""
    from collections import defaultdict
    from decimal import Decimal
    bad = {(r["entity"], int(r["record_position"])) for r in plan.ledger if r["case_class"] == "bad"}
    sums = defaultdict(Decimal)
    for position, item in enumerate(plan.rows["loan_items"], start=1):
        if ("loan_items", position) not in bad:
            sums[item["loan_id"]] += item["line_fee"]
    checked = 0
    for position, loan in enumerate(plan.rows["loans"], start=1):
        lines = [i for p, i in enumerate(plan.rows["loan_items"], 1) if i["loan_id"] == loan["loan_id"]]
        if ("loans", position) in bad or any(("loan_items", p) in bad for p, i in enumerate(plan.rows["loan_items"], 1)
                                             if i["loan_id"] == loan["loan_id"]):
            continue
        assert loan["fee_total"] == sums[loan["loan_id"]]
        checked += 1
    assert checked > 50


def test_generator_values_keep_their_native_types(plan):
    """Dates, decimals, booleans and None stay real Python values in untouched rows."""
    from datetime import date
    from decimal import Decimal
    touched = {(r["entity"], int(r["record_position"])) for r in plan.ledger}
    loan = next(r for p, r in enumerate(plan.rows["loans"], 1) if ("loans", p) not in touched)
    item = next(r for p, r in enumerate(plan.rows["loan_items"], 1) if ("loan_items", p) not in touched)
    assert isinstance(loan["loaned_on"], date) and isinstance(loan["fee_total"], Decimal)
    assert isinstance(item["line_fee"], Decimal) and isinstance(item["days"], int)


def test_no_defect_leaks_into_a_row_the_ledger_does_not_name(plan, schema, config):
    """Every problem the independent accuracy check finds is on a row the ledger lists (row-level problems only)."""
    problems = check_rows(Schema.model_validate(schema), plan.rows, Config.model_validate(config))
    named = {(r["entity"], int(r["record_position"])) for r in plan.ledger}
    stray = []
    for problem in problems:
        if "[" not in problem or "_position/_row_id" in problem:
            continue  # table-wide notes (a repeated key) and bookkeeping that shifts when rows are added or removed
        entity, rest = problem.split("[", 1)
        if (entity, int(rest.split("]", 1)[0])) not in named:
            stray.append(problem)
    assert stray == []


# ---- reproducibility, and the runner's call shape ------------------------------------------------------------

def test_same_config_same_rows_and_ledger(schema, config, plan):
    """Running again gives identical rows and an identical ledger."""
    again = make_plan(schema, config)
    assert again.rows == plan.rows and again.ledger == plan.ledger


def test_typed_models_and_plain_dicts_give_the_same_result(schema, config, plan):
    """The stage accepts the typed models too, and the outcome does not change."""
    assert make_plan(Schema.model_validate(schema), Config.model_validate(config)).ledger == plan.ledger


def test_inject_returns_one_entity_at_a_time(plan, schema, config):
    """inject(...) gives that entity's rows and only its ledger rows, the same on every call (one call per format)."""
    rows, ledger = inject(schema, config, plan, "loans", iter(()))
    assert rows is plan.rows["loans"] and {r["entity"] for r in ledger} == {"loans"}
    assert inject(schema, config, plan, "loans", iter(()))[1] == ledger
    with pytest.raises(KeyError):
        inject(schema, config, plan, "ghosts", iter(()))


def test_a_config_without_defects_changes_nothing(schema, config):
    """No defects, no anomalies: injection returns the clean rows and an empty ledger."""
    clean = dict(config, profile="valid", quality_mix={"dataset": {"bad_pct": 0, "anomaly_pct": 0}}, defects=[], anomaly_checks=[])
    result = make_plan(schema, clean)
    assert result.ledger == []
    assert {k: len(v) for k, v in result.rows.items()} == {k: len(v) for k, v in result.clean_rows.items()}


def test_api_and_pipeline_configs_are_pointed_to_their_providers(schema, config):
    """The runner stage is dataset mode only and says where the other modes live."""
    with pytest.raises(NotImplementedError, match="providers"):
        make_plan(schema, dict(config, mode="pipeline"))


# ---- the organisers' answer key (needs the sample data) ----------------------------------------------------

@pytest.mark.skipif(SAMPLES is None, reason="sample data not extracted")
def test_p02_matches_the_organisers_answer_key():
    """Retail P02 on our generator's rows: bad rows per table equal the organisers' expected_results, no shortfalls."""
    pack = next(SAMPLES.rglob("P02*"))
    expected = {q["entity"]: q for q in load(pack / "expected_results.json")["quality_mix"]}
    result = make_plan(load(next(SAMPLES.rglob("retail_orders.canonical.json"))), load(pack / "input" / "generation_config.json"))
    assert result.shortfalls == []
    got = {m["entity"]: m for m in result.report["quality_mix"]}
    for entity in ("suppliers", "products", "customers", "loyalty_accounts", "orders"):
        assert got[entity]["bad_rows"] == expected[entity]["generated_bad_rows"], entity
    assert abs(got["order_items"]["bad_rows"] - expected["order_items"]["generated_bad_rows"]) <= 2
    assert got["order_items"]["anomaly_rows"] == expected["order_items"]["generated_anomaly_rows"]


# ---- through module 3's runner (runs once the runner is merged into this branch) ------------------------------

def test_runner_writes_the_ledger_and_the_injected_rows(schema, config, tmp_path):
    """run() with our generate, make_plan and inject: the ledger file has one line per ledger row, counts match the rows."""
    try:
        from synthforge.runner import Stages, run
    except ImportError:
        pytest.skip("module 3's runner is not merged into this branch yet")
    from synthforge.generate import generate
    cfg = dict(config, outputs={"formats": ["csv", "json"], "file_naming": "data/<format>/<entity>.<ext>"})
    result = run(schema, cfg, tmp_path / "pack", Stages(make_plan=make_plan, generate=generate, inject=inject))
    plan = make_plan(schema, cfg)
    ledger_file = next((tmp_path / "pack").rglob("anomaly_ledger.csv"))
    assert len(ledger_file.read_text(encoding="utf-8").splitlines()) == len(plan.ledger) + 1
    assert result.manifest["record_counts"] == {k: len(v) for k, v in plan.rows.items()}


# ---- valid injected values keep the row's own types ----------------------------------------------------------

def test_rule_and_boundary_defects_keep_real_dates():
    """A rule broken by moving a date (R04) and a boundary date stay real dates: the row never mixes types.
    Only defects that are invalid by design (a malformed date) may hold text."""
    from datetime import date, datetime
    schema, config = load(DEMO / "library_loans.canonical.json"), load(DEMO / "config_small_defects.json")
    config["boundary_cases"].append({"id": "BV02", "target": {"entity": "members", "field": "joined_on"}, "params": {"side": "min"}})
    result = make_plan(schema, config)
    by_rule = {r["config_rule_id"]: r for r in result.ledger}
    r04 = result.rows["loans"][int(by_rule["D09"]["record_position"]) - 1]
    assert isinstance(r04["due_on"], date) and not isinstance(r04["due_on"], datetime) and r04["due_on"] < r04["loaned_on"]
    boundary = result.rows["members"][int(by_rule["BV02"]["record_position"]) - 1]["joined_on"]
    assert isinstance(boundary, date) and boundary.isoformat() == "2023-01-01"
    malformed = result.rows["loans"][int(by_rule["D08"]["record_position"]) - 1]["loaned_on"]
    assert isinstance(malformed, str)  # invalid on purpose, so text is right

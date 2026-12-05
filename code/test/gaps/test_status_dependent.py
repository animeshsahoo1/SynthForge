"""Gap B: the status_dependent rule (requirement 10, "status-dependent values") in every layer:
rule functions, generator, independent conformance check, defect engine, validator and reconciliation."""

from __future__ import annotations

import copy
import csv
import json
import random

import pytest

from synthforge import rules
from synthforge.generate import generate
from synthforge.generate.conformance import check_rows
from synthforge.model import Config, Schema
from synthforge.planner import default_stages
from synthforge.runner import run
from synthforge.validate import validate

RULE = {"rule_id": "R01", "type": "status_dependent", "entity": "orders", "field": "status",
        "description": "Shipped orders have a ship date; cancelled ones have none and a refund state.",
        "cases": [{"in": ["SHIPPED", "DELIVERED"], "required": ["shipped_at"]},
                  {"in": ["CANCELLED"], "empty": ["shipped_at"],
                   "allowed": {"payment_state": ["REFUNDED", "VOIDED"]}}]}

SCHEMA = {"schema_id": "sd", "schema_version": "1.0.0", "entities": [{
    "name": "orders", "primary_key": ["order_id"], "fields": [
        {"name": "order_id", "type": "string", "required": True, "unique": True, "pattern": "^O[0-9]{6}$"},
        {"name": "status", "type": "category", "required": True,
         "enum": ["NEW", "SHIPPED", "DELIVERED", "CANCELLED"]},
        {"name": "shipped_at", "type": "timestamp", "required": False},
        {"name": "payment_state", "type": "category", "required": True,
         "enum": ["PAID", "PENDING", "REFUNDED", "VOIDED"]},
        {"name": "amount", "type": "decimal", "required": True, "min": 1, "max": 500, "scale": 2}]}],
    "relationships": [], "rules": [RULE]}


def config(n=400, **extra):
    return {"config_id": "SD", "schema": {"path": "sd.json"}, "seed": 3, "volume": {"orders": n},
            "outputs": {"formats": ["csv", "json"]}, **extra}


# ------------------------------------------------------------------ rule functions

@pytest.mark.parametrize("row,ok", [
    ({"status": "NEW", "shipped_at": None, "payment_state": "PAID"}, True),          # no case applies
    ({"status": "NEW", "shipped_at": "2026-01-01T00:00:00Z", "payment_state": "PAID"}, True),
    ({"status": "SHIPPED", "shipped_at": "2026-01-01T00:00:00Z", "payment_state": "PAID"}, True),
    ({"status": "SHIPPED", "shipped_at": None, "payment_state": "PAID"}, False),
    ({"status": "SHIPPED", "shipped_at": "", "payment_state": "PAID"}, False),       # blank counts as empty
    ({"status": "DELIVERED", "shipped_at": None, "payment_state": "PAID"}, False),
    ({"status": "CANCELLED", "shipped_at": None, "payment_state": "REFUNDED"}, True),
    ({"status": "CANCELLED", "shipped_at": "2026-01-01T00:00:00Z", "payment_state": "REFUNDED"}, False),
    ({"status": "CANCELLED", "shipped_at": None, "payment_state": "PAID"}, False),
    ({"status": "CANCELLED", "shipped_at": None, "payment_state": None}, True),       # empty is not "outside"
    ({"status": None, "shipped_at": None, "payment_state": "PAID"}, True),
])
def test_check(row, ok):
    assert rules.check(RULE, row) is ok


def test_fields_used_and_definition():
    assert rules.fields_used(RULE) == ["status", "shipped_at", "payment_state"]
    assert rules.definition_problem(RULE) is None


@pytest.mark.parametrize("change,msg", [
    ({"field": None}, "missing field"),
    ({"cases": []}, "missing cases"),
    ({"cases": [{"in": [], "required": ["x"]}]}, "non-empty 'in'"),
    ({"cases": [{"in": ["A"]}]}, "required, empty or allowed"),
    ({"cases": [{"in": ["A"], "required": "x"}]}, "list of field names"),
    ({"cases": [{"in": ["A"], "allowed": {"x": []}}]}, "non-empty value lists"),
    ({"cases": [{"in": ["A"], "required": ["x"], "empty": ["x"]}]}, "both required and empty"),
    ({"cases": [{"in": ["A"], "required": ["status"]}]}, "status field itself"),
])
def test_bad_definitions(change, msg):
    rule = {**RULE, **change}
    if rule["field"] is None:
        del rule["field"]
    assert msg in rules.definition_problem(rule)


def test_violate_breaks_exactly_this_rule():
    row = {"status": "SHIPPED", "shipped_at": "2026-01-01T00:00:00Z", "payment_state": "PAID"}
    assert rules.violate(RULE, row) == ("shipped_at", "2026-01-01T00:00:00Z", None) and not rules.check(RULE, row)
    row = {"status": "NEW", "shipped_at": None, "payment_state": "PAID"}            # switch to a broken status
    field, old, new = rules.violate(RULE, row)
    assert field == "status" and old == "NEW" and new in ("SHIPPED", "DELIVERED", "CANCELLED")
    assert not rules.check(RULE, row)
    broken = {"status": "SHIPPED", "shipped_at": None, "payment_state": "PAID"}
    assert rules.violate(RULE, dict(broken)) is None                                  # already broken


def test_enforce():
    row = {"status": "CANCELLED", "shipped_at": "2026-01-01T00:00:00Z", "payment_state": "PAID"}
    rules.enforce(RULE, row)
    assert row == {"status": "CANCELLED", "shipped_at": None, "payment_state": "REFUNDED"}
    assert rules.check(RULE, row)
    row = {"status": "SHIPPED", "shipped_at": None, "payment_state": "PAID"}         # needs the generator
    rules.enforce(RULE, row)
    assert row["shipped_at"] is None


# ------------------------------------------------------------------ generator + conformance

def test_generated_rows_obey_the_rule_and_cover_every_case():
    rows = list(generate(SCHEMA, config(), "orders"))
    assert all(rules.check(RULE, r) for r in rows)
    statuses = {r["status"] for r in rows}
    assert statuses == {"NEW", "SHIPPED", "DELIVERED", "CANCELLED"}
    assert all(r["shipped_at"] is not None for r in rows if r["status"] in ("SHIPPED", "DELIVERED"))
    cancelled = [r for r in rows if r["status"] == "CANCELLED"]
    assert cancelled and all(r["shipped_at"] is None and r["payment_state"] in ("REFUNDED", "VOIDED") for r in cancelled)
    assert any(r["shipped_at"] is not None for r in rows if r["status"] == "NEW")   # unconstrained stays free
    assert check_rows(Schema.model_validate(SCHEMA), {"orders": rows}, Config.model_validate(config())) == []


def test_sparse_profile_keeps_required_case_fields():
    rows = list(generate(SCHEMA, config(optional_field_null_rate=0.9), "orders"))
    assert all(rules.check(RULE, r) for r in rows)


def test_conformance_reports_each_kind_of_break():
    rows = list(generate(SCHEMA, config(30), "orders"))
    bad = copy.deepcopy(rows)
    s = next(r for r in bad if r["status"] == "SHIPPED")
    c = next(r for r in bad if r["status"] == "CANCELLED")
    s["shipped_at"] = None
    c["payment_state"] = "PAID"
    problems = check_rows(Schema.model_validate(SCHEMA), {"orders": bad}, Config.model_validate(config(30)))
    assert any("shipped_at is required when status is SHIPPED" in p for p in problems)
    assert any("payment_state 'PAID' is not allowed when status is CANCELLED" in p for p in problems)


# ------------------------------------------------------------------ defect engine, writers, validator

def defect_config(count=12):
    return config(300, defects=[{"id": "D01", "defect_id": "INCONSISTENT_FIELD_COMBINATION",
                                 "target": {"entity": "orders", "rule": "R01"}, "count": count}])


def test_full_pack_injects_and_validator_catches_every_break(tmp_path):
    cfg = defect_config()
    stages = default_stages(validate=lambda root: validate(root, SCHEMA, cfg))
    res = run(SCHEMA, cfg, tmp_path / "pack", stages)
    ledger = list(csv.DictReader(open(res.pack_root / "output" / "anomaly_ledger.csv", encoding="utf-8")))
    assert len(ledger) == 12 and {r["expected_check"] for r in ledger} == {"rule:R01"}
    assert {r["field"] for r in ledger} <= {"shipped_at", "status", "payment_state"}
    summary = res.manifest["results"]["summary"]
    assert (summary["status"], summary["missed_defects"], summary["unexplained_findings"]) == ("PASS", 0, 0)
    data = json.loads((res.pack_root / "output/data/json/orders.json").read_text())
    broken = [r for r in data if not rules.check(RULE, r)]
    assert len(broken) == 12                                                     # exactly the ledger rows


def test_same_seed_same_pack(tmp_path):
    a = run(SCHEMA, defect_config(5), tmp_path / "a", default_stages())
    b = run(SCHEMA, defect_config(5), tmp_path / "b", default_stages())
    assert a.manifest["fingerprint"] == b.manifest["fingerprint"]


def test_validator_flags_a_hand_made_break(tmp_path):
    cfg = config(40)
    res = run(SCHEMA, cfg, tmp_path / "p", default_stages())
    path = res.pack_root / "output/data/json/orders.json"
    data = json.loads(path.read_text())
    victim = next(r for r in data if r["status"] in ("SHIPPED", "DELIVERED"))
    victim["shipped_at"] = None
    path.write_text(json.dumps(data, indent=2))
    (res.pack_root / "output/data/csv/orders.csv").unlink()                     # keep one format consistent
    report = validate(res.pack_root, SCHEMA, cfg, write=False)
    text = json.dumps(report)
    assert "rule:R01" in text


# ------------------------------------------------------------------ short form

SHORT = {"rule_id": "R02", "type": "status_dependent", "entity": "m", "field": "kwh",
         "when": {"field": "status", "in": ["OUTAGE"]}, "value": 0}
METER = {"schema_id": "m", "schema_version": "1", "relationships": [], "rules": [SHORT], "entities": [{
    "name": "m", "primary_key": ["id"], "fields": [
        {"name": "id", "type": "uuid", "required": True},
        {"name": "status", "type": "category", "required": True, "enum": ["OK", "OUTAGE"]},
        {"name": "kwh", "type": "integer", "required": True, "min": 0, "max": 99}]}]}


def test_short_form_everywhere(tmp_path):
    assert rules.definition_problem(SHORT) is None and rules.fields_used(SHORT) == ["status", "kwh"]
    assert rules.check(SHORT, {"status": "OUTAGE", "kwh": 0}) and not rules.check(SHORT, {"status": "OUTAGE", "kwh": 3})
    assert rules.check(SHORT, {"status": "OK", "kwh": 3})
    cfg = {"config_id": "M", "schema": {"path": "m"}, "seed": 1, "volume": {"m": 200}, "outputs": {"formats": ["json"]}}
    rows = list(generate(METER, cfg, "m"))
    assert all(r["kwh"] == 0 for r in rows if r["status"] == "OUTAGE") and any(r["kwh"] for r in rows)
    assert check_rows(Schema.model_validate(METER), {"m": rows}, Config.model_validate(cfg)) == []
    cfg["defects"] = [{"id": "D1", "defect_id": "INCONSISTENT_FIELD_COMBINATION", "target": {"entity": "m", "rule": "R02"},
                       "count": 6}]
    res = run(METER, cfg, tmp_path / "p", default_stages(validate=lambda root: validate(root, METER, cfg)))
    summary = res.manifest["results"]["summary"]
    assert res.ledger_rows == 6 and (summary["status"], summary["missed_defects"], summary["unexplained_findings"]) == ("PASS", 0, 0)

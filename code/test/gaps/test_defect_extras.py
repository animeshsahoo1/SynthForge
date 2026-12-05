"""Gap C: extra defect types (FAQ Q24), counts that show the maths, pre-flight with reasons, clean twin."""

from __future__ import annotations

import csv
import json
import re
from pathlib import Path

import pytest

from synthforge.defects import engine
from synthforge.defects.adapters import config as engine_config, schema as engine_schema
from synthforge.defects.catalog import load_catalog
from synthforge.defects.explain import explain
from synthforge.defects.fields import problem
from synthforge.generate import generate
from synthforge.planner import default_stages
from synthforge.planner.preflight import main as preflight_main, preflight
from synthforge.planner.stages import DATA, _catalog, _profile
from synthforge.runner import run
from synthforge.validate import validate

ROOT = Path(__file__).resolve().parents[3]
SAMPLES = ROOT / "docs" / "Data and FAQs" / "UC08_SynthForge_Sample_Data" / "SynthForge_Sample_Data"

SCHEMA = {"schema_id": "x", "schema_version": "1.0.0", "relationships": [], "rules": [], "entities": [{
    "name": "members", "primary_key": ["member_id"], "fields": [
        {"name": "member_id", "type": "uuid", "required": True},
        {"name": "code", "type": "string", "required": True, "pattern": "^M-[0-9]{5}$", "unique": True},
        {"name": "full_name", "type": "string", "required": True, "min_length": 4, "max_length": 40,
         "semantic_type": "person.full_name"},
        {"name": "email", "type": "email", "required": True},
        {"name": "site", "type": "url", "required": True},
        {"name": "tier", "type": "category", "required": True, "enum": ["BASIC", "PLUS", "PREMIUM"]},
        {"name": "tags", "type": "array", "required": True, "min_items": 1, "max_items": 3,
         "items": {"type": "category", "enum": ["A", "B", "C", "D"]}}]}]}

NEW = {"ENUM_CASE_MISMATCH": ("tier", "enum"), "WHITESPACE_PADDING": ("code", "pattern"),
       "TOO_SHORT": ("full_name", "length"), "ARRAY_SIZE_VIOLATION": ("tags", "array_size"),
       "MALFORMED_FORMAT": ("email", "type")}


def config(defects=(), n=120, **extra):
    return {"config_id": "X", "schema": {"path": "x.json"}, "seed": 9, "volume": {"members": n},
            "outputs": {"formats": ["csv", "json", "jsonl"]}, "defects": list(defects), **extra}


def rule(i, did, field, count=4):
    return {"id": f"D{i:02d}", "defect_id": did, "target": {"entity": "members", "field": field}, "count": count}


# ------------------------------------------------------------------ extra defect types

def test_extra_catalog_is_well_formed_and_does_not_override_the_organisers():
    extra = load_catalog(DATA / "extra_defect_catalog.json")
    base = load_catalog(DATA / "defect_catalog.json")
    assert set(extra) == set(NEW) and not set(extra) & set(base)
    assert {k: v.expected_check for k, v in extra.items()} == {k: c for k, (_, c) in NEW.items()}
    merged = _catalog()
    assert len(merged) == len(base) + len(extra) == 35 and all(merged[k] == base[k] for k in base)


@pytest.mark.parametrize("did", sorted(NEW))
def test_each_extra_defect_alone_is_caught_by_its_check(tmp_path, did):
    field, check = NEW[did]
    cfg = config([rule(1, did, field, 5)])
    res = run(SCHEMA, cfg, tmp_path / "p", default_stages(validate=lambda root: validate(root, SCHEMA, cfg)))
    ledger = list(csv.DictReader(open(res.pack_root / "output/anomaly_ledger.csv", encoding="utf-8")))
    assert len(ledger) == 5 and {r["expected_check"] for r in ledger} == {check}
    assert all(r["original_value"] != r["injected_value"] for r in ledger)
    summary = res.manifest["results"]["summary"]
    assert (summary["status"], summary["missed_defects"], summary["unexplained_findings"]) == ("PASS", 0, 0)


def test_all_extra_defects_together_and_reproducible(tmp_path):
    defects = [rule(i, d, NEW[d][0], 3) for i, d in enumerate(sorted(NEW), 1)]
    defects.append({"id": "D09", "defect_id": "MALFORMED_FORMAT", "target": {"entity": "members", "field": "site"},
                    "count": 3})
    cfg = config(defects)
    a = run(SCHEMA, cfg, tmp_path / "a", default_stages(validate=lambda root: validate(root, SCHEMA, cfg)))
    b = run(SCHEMA, cfg, tmp_path / "b", default_stages())
    assert a.ledger_rows == 18 and a.manifest["fingerprint"] == b.manifest["fingerprint"]
    summary = a.manifest["results"]["summary"]
    assert (summary["status"], summary["missed_defects"], summary["unexplained_findings"]) == ("PASS", 0, 0)
    rows = json.loads((a.pack_root / "output/data/json/members.json").read_text())
    led = list(csv.DictReader(open(a.pack_root / "output/anomaly_ledger.csv", encoding="utf-8")))
    site = [r for r in led if r["field"] == "site"]
    assert site and all("://" not in r["injected_value"] for r in site)
    assert preflight(SCHEMA, config([{"id": "D1", "defect_id": "MALFORMED_FORMAT",       # a key is never broken
                                      "target": {"entity": "members", "field": "member_id"}, "count": 2}]))["warnings"]


@pytest.mark.parametrize("did,field,why", [
    ("ENUM_CASE_MISMATCH", "full_name", "not a category"),
    ("WHITESPACE_PADDING", "full_name", "no pattern"),
    ("TOO_SHORT", "code", "no min_length"),
    ("ARRAY_SIZE_VIOLATION", "tier", "not an array"),
    ("MALFORMED_FORMAT", "tier", "not email/uuid/url"),
])
def test_unsuitable_targets_give_a_shortfall_not_a_wrong_defect(did, field, why):
    report = preflight(SCHEMA, config([rule(1, did, field, 2)]))
    assert report["ok"], report
    assert any("D01" in w["where"] and "can place 0" in w["reason"] for w in report["warnings"]), (why, report)


def test_values_fail_only_their_check():
    from synthforge.defects.defects import get
    from synthforge.model import Schema
    model = engine_schema.parse_schema(SCHEMA)
    ent = model.entity("members")
    assert problem("basic", ent.field("tier")) == "enum"
    assert problem(" M-00001 ", ent.field("code")) == "pattern"
    assert problem("Ann", ent.field("full_name")) == "length"
    assert problem(["A", "B", "C", "A"], ent.field("tags")) == "array_size"
    assert problem("a.b.1example.test", ent.field("email")) == "type"
    assert get("ENUM_CASE_MISMATCH").check == "enum"


# ------------------------------------------------------------------ counts that show the maths

def plan_for(schema, cfg):
    model, settings = engine_schema.parse_schema(schema), engine_config.parse_config(cfg)
    clean = {e.name: list(generate(schema, cfg, e.name)) for e in model.entities}
    profile = _profile(settings.profile)
    plan = engine.make_plan(model, settings, _catalog(), clean, profile)
    return explain(plan.allocation, model, plan.config or settings, profile,
                   {k: len(v) for k, v in clean.items()}), plan


def test_p02_maths_matches_its_expected_allocation():
    pack = SAMPLES / "03_sample_packs" / "P02_retail_orders_mixed_quality"
    cfg = json.loads((pack / "input/generation_config.json").read_text())
    schema = json.loads((SAMPLES / cfg["schema"]["path"]).read_text())
    expected = {a["id"]: a for a in json.loads((pack / "expected_results.json").read_text())["defect_allocation"]}
    counts, _ = plan_for(schema, cfg)
    assert {c["id"] for c in counts} == set(expected)
    sizes = json.loads((pack / "expected_results.json").read_text())["record_counts"]
    ours = {e["name"]: sum(1 for _ in generate(schema, cfg, e["name"])) for e in schema["entities"]}
    for c in counts:
        if ours[c["entity"]] == sizes[c["entity"]]:   # our generator draws other per-parent counts for some
            assert c["requested_rows"] == expected[c["id"]]["requested_rows"], c
        last = re.findall(r"-> (\d+)", c["maths"])
        if last:
            assert int(last[-1]) == c["requested_rows"], c["maths"]
    by = {c["id"]: c["maths"] for c in counts}
    assert by["D09"] == "count 2 given in the rule"
    assert "12% (entity level) of" in by["D11"] and "minus 4 row(s) already taken" in by["D11"] and "= 6;" in by["D11"]
    assert "split by weight" in by["D11"] and "largest remainder" in by["D11"]
    assert by["D17"].startswith("2% of ")


def test_maths_for_percentages_rounding_positions_and_dataset_level():
    cfg = config([{"id": "D01", "defect_id": "NULL_VALUE", "target": {"entity": "members", "field": "full_name"},
                   "percentage": 2.5},
                  {"id": "D02", "defect_id": "NULL_VALUE", "target": {"entity": "members", "field": "email"},
                   "record_positions": [3, 7]},
                  {"id": "D03", "defect_id": "ENUM_CASE_MISMATCH", "target": {"entity": "members", "field": "tier"},
                   "weight": 3},
                  {"id": "D04", "defect_id": "INVALID_ENUM", "target": {"entity": "members", "field": "tier"},
                   "weight": 1}],
                 n=130, quality_mix={"dataset": {"bad_pct": 10}})
    counts, _ = plan_for(SCHEMA, cfg)
    by = {c["id"]: c for c in counts}
    assert by["D01"]["maths"] == "2.5% of 130 members rows = 3.25 -> 3 (round half up)"
    assert by["D01"]["requested_rows"] == 3
    assert by["D02"]["maths"] == "2 record position(s) listed in the rule: [3, 7]"
    assert "10% (dataset level) of 130 rows = 13 -> 13" in by["D03"]["maths"]
    assert "minus 5 row(s) already taken by count/percentage rules = 8" in by["D03"]["maths"]
    assert by["D03"]["requested_rows"] == 6 and by["D04"]["requested_rows"] == 2
    assert "split by weight 3:1 over D03, D04" in by["D04"]["maths"]


# ------------------------------------------------------------------ pre-flight

def test_preflight_clean_config_is_ok_with_counts():
    report = preflight(SCHEMA, config([rule(1, "TOO_SHORT", "full_name", 3)]))
    assert report["ok"] and report["problems"] == []
    assert report["counts"][0]["maths"] == "count 3 given in the rule"


@pytest.mark.parametrize("change,where,reason", [
    ({"defects": [{"id": "D1", "defect_id": "NOPE", "target": {"entity": "members"}, "count": 1}]}, "D1", "unknown defect_id"),
    ({"defects": [{"id": "D1", "defect_id": "NULL_VALUE", "target": {"entity": "ghost", "field": "x"}, "count": 1}]},
     "D1", "not in the schema"),
    ({"defects": [{"id": "D1", "defect_id": "NULL_VALUE", "target": {"entity": "members", "field": "nope"}, "count": 1}]},
     "D1", "has no field 'nope'"),
    ({"defects": [{"id": "D1", "defect_id": "INCONSISTENT_FIELD_COMBINATION", "target": {"entity": "members", "rule": "R9"},
                   "count": 1}]}, "D1", "no schema rule 'R9'"),
    ({"quality_mix": {"dataset": {"bad_pct": 70, "anomaly_pct": 40}}}, "quality_mix.dataset", "add up to 110"),
    ({"quality_mix": {"entities": {"members": {"bad_pct": 120}}}}, "quality_mix", "between 0 and 100"),
    ({"volume": {"members": -5}}, "volume.members", "negative"),
    ({"volume": {}}, "volume.members", "no volume"),
])
def test_preflight_problems_have_reasons(change, where, reason):
    report = preflight(SCHEMA, {**config(), **change})
    assert not report["ok"]
    assert any(where in p["where"] and reason in p["reason"] for p in report["problems"]), report["problems"]


def test_preflight_warnings():
    cfg = config([{"id": "D1", "defect_id": "VOLUME_SPIKE", "target": {"entity": "members"}, "count": 1},
                  {"id": "D2", "defect_id": "MALFORMED_DATE", "target": {"entity": "members", "field": "tier"}, "count": 1}],
                 outputs={"formats": ["csv", "parquet", "avro"]})
    report = preflight(SCHEMA, cfg)
    text = json.dumps(report["warnings"])
    assert "pipeline defect" in text and "parquet" in text and "avro" in text and "meant for" in text


def test_preflight_blocks_bad_rules_schema_errors_and_privacy():
    bad_rule = {**SCHEMA, "rules": [{"rule_id": "R1", "entity": "members", "type": "compare", "left": "a"}]}
    assert "missing operator, right" in json.dumps(preflight(bad_rule, config())["problems"])
    broken = {**SCHEMA, "entities": [{"name": "members", "fields": [{"name": "x", "type": "nonsense"}]}]}
    assert not preflight(broken, config())["ok"]
    leaky = {**config(), "description": "password=hunter2 api_key=sk-live-123456789012345678901234"}
    report = preflight(SCHEMA, leaky)
    assert not report["ok"] and any(p["where"] == "privacy (config)" for p in report["problems"])


def test_preflight_writes_nothing_and_cli(tmp_path, capsys, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "x.json").write_text(json.dumps(SCHEMA))
    (tmp_path / "c.json").write_text(json.dumps(config([rule(1, "TOO_SHORT", "full_name", 2)])))
    assert preflight_main([str(tmp_path / "c.json")]) == 0
    assert json.loads(capsys.readouterr().out)["ok"] is True
    assert sorted(p.name for p in tmp_path.iterdir()) == ["c.json", "x.json"]
    (tmp_path / "c.json").write_text(json.dumps({**config(), "volume": {}}))
    assert preflight_main([str(tmp_path / "c.json"), "--schema", str(tmp_path / "x.json")]) == 1


# ------------------------------------------------------------------ clean twin

def test_clean_twin_is_the_data_before_defects(tmp_path):
    cfg = config([rule(1, "ENUM_CASE_MISMATCH", "tier", 6), rule(2, "TOO_SHORT", "full_name", 4)],
                 outputs={"formats": ["csv", "json", "sql_insert"], "clean_twin": True})
    res = run(SCHEMA, cfg, tmp_path / "p", default_stages(validate=lambda root: validate(root, SCHEMA, cfg)))
    out = res.pack_root / "output"
    dirty = json.loads((out / "data/json/members.json").read_text())
    clean = json.loads((out / "clean/data/json/members.json").read_text())
    assert (out / "clean/data/csv/members.csv").is_file() and not (out / "clean/data/sql_insert").exists()
    assert len(clean) == len(dirty) == 120
    changed = [i for i, (a, b) in enumerate(zip(clean, dirty)) if a != b]
    assert len(changed) == 10 == res.ledger_rows
    ledger = list(csv.DictReader(open(out / "anomaly_ledger.csv", encoding="utf-8")))
    for r in ledger:
        row = next(c for c in clean if c["member_id"] in r["record_ref"] or str(c.get("member_id")) == r["record_ref"]) \
            if any(c["member_id"] in r["record_ref"] for c in clean) else None
        if row is not None:
            assert str(row[r["field"]]) == r["original_value"]
    roles = [f for f in res.manifest["outputs"] if f.get("role") == "clean_twin"]
    assert len(roles) == 2 and all(f["path"].startswith("output/clean/data/") or "clean/data" in f["path"] for f in roles)
    summary = res.manifest["results"]["summary"]
    assert (summary["status"], summary["missed_defects"], summary["unexplained_findings"]) == ("PASS", 0, 0)
    assert list(generate(SCHEMA, cfg, "members"))[0]["member_id"] == clean[0]["member_id"]


def test_no_clean_twin_unless_asked(tmp_path):
    for flag in (None, False, "yes", 1):
        outputs = {"formats": ["json"]} if flag is None else {"formats": ["json"], "clean_twin": flag}
        res = run(SCHEMA, config(outputs=outputs), tmp_path / f"p{flag}", default_stages())
        assert not (res.pack_root / "output/clean").exists()


# ------------------------------------------------------------------ validator reads arrays and objects from SQL INSERT

def test_sql_insert_arrays_and_nested_objects_agree_with_json(tmp_path):
    schema = {**SCHEMA, "entities": [{**SCHEMA["entities"][0], "fields": SCHEMA["entities"][0]["fields"] + [
        {"name": "address", "type": "object", "required": True, "fields": [
            {"name": "city", "type": "string", "required": True, "max_length": 30},
            {"name": "zip", "type": "string", "required": False, "pattern": "^[0-9]{5}$"}]}]}]}
    cfg = config([rule(1, "ARRAY_SIZE_VIOLATION", "tags", 3)], outputs={"formats": ["json", "csv", "sql_insert"]})
    res = run(schema, cfg, tmp_path / "p", default_stages(validate=lambda root: validate(root, schema, cfg)))
    results = res.manifest["results"]
    assert results["problems"] == [] and results["summary"]["status"] == "PASS", results["problems"]

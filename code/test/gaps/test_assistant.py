"""Gap F: rule-based schema assistant (no LLM): suggestions, patches, CLI, safety on every known schema."""

from __future__ import annotations

import glob
import json
from pathlib import Path

import pytest

from synthforge.assistant import apply, main, suggest
from synthforge.generate import generate
from synthforge.model import Schema

ROOT = Path(__file__).resolve().parents[3]

ROUGH = {"schema_id": "rough", "schema_version": "0.1", "entities": [
    {"name": "customers", "fields": [
        {"name": "customer_id", "type": "string"},
        {"name": "email_address", "type": "string"},
        {"name": "homepage", "type": "string"},
        {"name": "country_code", "type": "string"},
        {"name": "signup_date", "type": "string"},
        {"name": "birth_date", "type": "date"},
        {"name": "tier", "type": "string"},
        {"name": "notes", "type": "text"},
        {"name": "salary", "type": "decimal"}]},
    {"name": "orders", "primary_key": ["order_id"], "fields": [
        {"name": "order_id", "type": "uuid"},
        {"name": "customer_id", "type": "string", "required": True},
        {"name": "status", "type": "category", "enum": ["NEW", "SHIPPED", "CANCELLED"], "required": True},
        {"name": "shipped_at", "type": "timestamp"},
        {"name": "ordered_at", "type": "timestamp", "required": True},
        {"name": "quantity", "type": "integer"},
        {"name": "unit_price", "type": "decimal", "scale": 2},
        {"name": "line_total", "type": "decimal", "scale": 2}]}],
    "relationships": [], "rules": []}


def by_where(found):
    out = {}
    for s in found:
        out.setdefault(s["where"], []).append(s)
    return out


def test_suggestions_on_a_rough_schema():
    found = suggest(ROUGH)
    w = by_where(found)
    assert [s["id"] for s in found] == [f"S{i:02d}" for i in range(1, len(found) + 1)]
    msg = lambda where: " ".join(s["message"] for s in w.get(where, []))
    assert "no primary key; customer_id" in msg("customers")
    assert "email" in msg("customers.email_address") and "URL" in msg("customers.homepage")
    assert "country code" in msg("customers.country_code") and "looks like a date" in msg("customers.signup_date")
    assert "category" in msg("customers.tier") and "max_length" in msg("customers.notes")
    assert "personal or secret" in msg("customers.salary") and "scale" in msg("customers.salary")
    assert "primary key column order_id should be required" in msg("orders.order_id")
    assert "matches the key of customers" in msg("orders.customer_id")
    rules = [s for s in found if s["kind"] == "rule"]
    types = sorted(op["rule"]["type"] for s in rules for op in s["patch"])
    assert types == ["compare", "derived_product", "min_age", "status_dependent"]
    compare = next(op["rule"] for s in rules for op in s["patch"] if op["rule"]["type"] == "compare")
    assert (compare["left"], compare["operator"], compare["right"]) == ("shipped_at", ">=", "ordered_at")
    sd = next(op["rule"] for s in rules for op in s["patch"] if op["rule"]["type"] == "status_dependent")
    assert sd["cases"] == [{"in": ["SHIPPED"], "required": ["shipped_at"]}]
    assert all(s["patch"] == [] for s in found if s["kind"] == "privacy")
    assert suggest(ROUGH) == found                                         # deterministic


def test_applied_schema_is_valid_generates_and_settles():
    found = suggest(ROUGH)
    new = apply(ROUGH, found)
    assert ROUGH["rules"] == [] and ROUGH["entities"][0].get("primary_key") is None      # input untouched
    model = Schema.model_validate(new)
    assert model.entity("customers").primary_key == ["customer_id"]
    assert {r.type for r in model.rules} == {"compare", "derived_product", "min_age", "status_dependent"}
    assert new["relationships"][0]["parent"] == "customers"
    again = suggest(new)
    assert not [s for s in again if s["kind"] in ("rule", "relationship", "key", "type")
                and s["where"] != "customers.tier"]                       # nothing it already fixed comes back
    cfg = {"schema": {"path": "x"}, "seed": 1, "volume": {"customers": 5, "orders": 20}}
    new["entities"][0]["fields"] = [f for f in new["entities"][0]["fields"] if f["name"] != "salary"]
    rows = list(generate(new, cfg, "orders"))
    assert len(rows) == 20 and all(r["line_total"] == r["quantity"] * r["unit_price"] for r in rows)
    assert all(r["shipped_at"] is not None for r in rows if r["status"] == "SHIPPED")


def test_apply_selected_and_unknown_op():
    found = suggest(ROUGH)
    one = found[0]["id"]
    new = apply(ROUGH, found, [one])
    assert new["entities"][0]["primary_key"] == ["customer_id"] and new["rules"] == []
    with pytest.raises(ValueError, match="unknown patch"):
        apply(ROUGH, [{"id": "S1", "patch": [{"op": "drop_table"}]}])


def test_rule_ids_never_collide():
    schema = json.loads(json.dumps(ROUGH))
    schema["rules"] = [{"rule_id": "R02", "entity": "orders", "type": "compare", "left": "x", "operator": ">=",
                        "right": "y"},
                       {"rule_id": "R04", "entity": "orders", "type": "compare", "left": "y", "operator": ">=",
                        "right": "x"}]
    ids = [op["rule"]["rule_id"] for s in suggest(schema) for op in s["patch"] if op["op"] == "add_rule"]
    assert len(ids) == 4 and not {"R02", "R04"} & set(ids) and len(ids) == len(set(ids))


def test_entity_without_any_id():
    found = suggest({"schema_id": "z", "entities": [{"name": "notes", "fields": [{"name": "body", "type": "text",
                                                                                   "max_length": 50}]}]})
    assert found[0]["message"].startswith("notes has no primary key and no *_id field") and found[0]["patch"] == []


SCHEMAS = sorted(glob.glob(str(ROOT / "samples" / "**" / "*.canonical.json"), recursive=True)
                 + glob.glob(str(ROOT / "docs" / "Data and FAQs" / "UC08_SynthForge_Sample_Data" / "**"
                                 / "*.canonical.json"), recursive=True))


def test_every_known_schema_gets_safe_suggestions():
    assert SCHEMAS
    for path in SCHEMAS:
        schema = json.loads(Path(path).read_text())
        found = suggest(schema)
        new = apply(schema, found)
        Schema.model_validate(new)                                        # still a valid schema
        assert len(new.get("rules", [])) >= len(schema.get("rules", [])), Path(path).name


def test_cli(tmp_path, capsys):
    (tmp_path / "s.json").write_text(json.dumps(ROUGH))
    assert main([str(tmp_path / "s.json")]) == 0
    listed = json.loads(capsys.readouterr().out)
    assert listed == suggest(ROUGH)
    assert main([str(tmp_path / "s.json"), "--apply", "S01,S02", "--out", str(tmp_path / "n.json")]) == 0
    assert json.loads((tmp_path / "n.json").read_text()) == apply(ROUGH, listed, ["S01", "S02"])
    assert main([str(tmp_path / "s.json"), "--apply", "all"]) == 0
    assert json.loads(capsys.readouterr().out) == apply(ROUGH, listed)
    assert main([str(tmp_path / "s.json"), "--apply", "S99"]) == 1

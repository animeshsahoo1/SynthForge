"""JSON Schema, OpenAPI and CSV importers: the organisers' native files must give the same model as their canonical JSON."""

import json
from pathlib import Path

import pytest

from synthforge.generate import GenerationContext, generate
from synthforge.generate.conformance import check_rows
from synthforge.model import Config
from synthforge.schema_service import SchemaImportError, detect_format, import_schema

ROOT = Path(__file__).resolve().parents[3]
PACKS = next((p for p in [
    ROOT / "code" / "test" / "fixtures",
    ROOT / "docs" / "Data and FAQs" / "UC08_SynthForge_Sample_Data" / "SynthForge_Sample_Data",
] if (p / "01_schemas").exists()), None)
pytestmark = pytest.mark.skipif(PACKS is None, reason="sample data not extracted")

# what must be equal: everything a generator or a validator reads (descriptions and text-vs-string excluded)
KEYS = ["type", "required", "min", "max", "min_length", "max_length", "scale", "pattern", "enum", "default",
        "min_items", "max_items", "csv_delimiter"]


def sample(name: str) -> Path:
    return next((PACKS / "01_schemas").rglob(name))


def spec(f) -> dict:
    out = {k: getattr(f, k) for k in KEYS if getattr(f, k) is not None and not (k == "min_items" and f.min_items == 0)}
    if f.items is not None:
        out["items"] = {k: getattr(f.items, k) for k in KEYS if getattr(f.items, k) is not None and k != "required"}
    if f.fields:
        out["fields"] = {n.name: spec(n) for n in f.fields}
    return out


def entity_specs(schema) -> dict:
    return {e.name: {f.name: spec(f) for f in e.fields} for e in schema.entities}


def same_model(imported, canonical, rename=None, ignore=()):
    got, want = entity_specs(imported), entity_specs(canonical)
    if rename:
        got = {rename.get(k, k): v for k, v in got.items()}
    assert list(got) == list(want)
    for entity in want:
        assert list(got[entity]) == list(want[entity]), "field order"
        for name, wanted in want[entity].items():
            actual = {k: v for k, v in got[entity][name].items() if k not in ignore}
            assert actual == {k: v for k, v in wanted.items() if k not in ignore}, f"{entity}.{name}"


# ---- JSON Schema -------------------------------------------------------------------------------

def test_json_schema_matches_canonical():
    """Both versions of the JSON Schema import to the same model as their canonical JSON."""
    for version in ("v1", "v2"):
        imported = import_schema(sample(f"shipment_event.{version}.schema.json")).schema
        canonical = import_schema(sample(f"shipment_event.{version}.canonical.json")).schema
        same_model(imported, canonical, rename={"shipment_event": "shipment_events"})
        assert imported.schema_version == canonical.schema_version, version
        entity = imported.entities[0]
        assert entity.primary_key == canonical.entities[0].primary_key == ["event_id"]
        assert entity.stream.model_dump() == canonical.entities[0].stream.model_dump()
        assert [r.model_dump(exclude={"description", "entity"}) for r in imported.rules] == \
               [r.model_dump(exclude={"description", "entity"}) for r in canonical.rules]


def test_json_schema_entity_name_can_be_given():
    result = import_schema(sample("shipment_event.v1.schema.json"), entity_name="shipment_events")
    assert result.schema.entities[0].name == "shipment_events"
    assert result.schema.rules[0].entity == "shipment_events"
    assert not any("entity named" in g for g in result.report.guesses)


def test_json_schema_generates_the_same_rows_as_canonical():
    """The imported model is equivalent for generation: same seed, same rows."""
    imported = import_schema(sample("shipment_event.v1.schema.json"), entity_name="shipment_events").schema
    canonical = import_schema(sample("shipment_event.v1.canonical.json")).schema
    cfg = Config.model_validate(json.loads(next(PACKS.rglob("P03*/input/generation_config.json")).read_text(encoding="utf-8")))
    rows = lambda s: list(generate(s, cfg, "shipment_events", GenerationContext(s, cfg)))
    assert rows(imported) == rows(canonical)


# ---- OpenAPI -----------------------------------------------------------------------------------

def test_openapi_matches_canonical():
    imported = import_schema(sample("appointments.openapi.yaml")).schema
    canonical = import_schema(sample("appointments.canonical.json")).schema
    same_model(imported, canonical, ignore=("min", "max"))  # OpenAPI has no date range; see the report test
    assert [e.primary_key for e in imported.entities] == [e.primary_key for e in canonical.entities]
    assert [r.model_dump(exclude={"description"}) for r in imported.rules] == \
           [r.model_dump(exclude={"description"}) for r in canonical.rules]
    assert [(e["method"], e["path"]) for e in imported.api["endpoints"]] == \
           [(e["method"], e["path"]) for e in canonical.api["endpoints"]]


def test_openapi_data_generated_from_import_is_correct():
    imported = import_schema(sample("appointments.openapi.yaml")).schema
    raw = json.loads(next(PACKS.rglob("P04*/input/generation_config.json")).read_text(encoding="utf-8"))
    cfg = Config.model_validate({**raw, "volume": {"appointment_request": 40, "appointment_created": 40}})
    data = {e.name: list(generate(imported, cfg, e.name, GenerationContext(imported, cfg))) for e in imported.entities}
    assert check_rows(imported, data, cfg) == []


def test_openapi_report_says_what_it_left_out_and_json_form_is_read():
    report = import_schema(sample("appointments.openapi.yaml")).report
    assert any("validation_error" in s and "batch_result" in s for s in report.skipped)
    assert any("no date range" in g for g in report.guesses)
    import yaml
    text = json.dumps(yaml.safe_load(sample("appointments.openapi.yaml").read_text(encoding="utf-8")))
    assert detect_format(text) == "openapi"
    assert [e.name for e in import_schema(text).schema.entities] == ["appointment_request", "appointment_created"]


# ---- CSV ---------------------------------------------------------------------------------------

def test_data_dictionary_matches_canonical():
    imported = import_schema(sample("event_registration.data_dictionary.csv"), entity_name="registrations").schema
    canonical = import_schema(sample("event_registration.canonical.json")).schema
    same_model(imported, canonical, ignore=("unique",))
    assert imported.entities[0].primary_key == ["registration_id"]
    assert imported.schema_id == "event_registration"


def test_data_dictionary_lists_rules_it_cannot_define():
    report = import_schema(sample("event_registration.data_dictionary.csv")).report
    for rule_id in ("R01", "R02", "R03", "R04"):
        assert any(s.startswith(rule_id) for s in report.skipped), rule_id


def test_data_dictionary_generates_valid_data():
    imported = import_schema(sample("event_registration.data_dictionary.csv"), entity_name="registrations").schema
    cfg = Config.model_validate(json.loads(next(PACKS.rglob("P05*/input/generation_config.json")).read_text(encoding="utf-8")))
    data = {"registrations": list(generate(imported, cfg, "registrations", GenerationContext(imported, cfg)))}
    assert check_rows(imported, data, cfg) == []


def test_template_types_are_guessed_and_reported():
    result = import_schema(sample("event_registration.template.csv"))
    fields = {f.name: f for f in result.schema.entities[0].fields}
    assert fields["registration_id"].type == "string"
    assert fields["email"].type == "email"
    assert fields["date_of_birth"].type == "date"
    assert fields["submitted_at"].type == "timestamp"
    assert fields["website"].type == "url" and not fields["website"].required
    assert fields["consent_marketing"].type == "boolean"
    assert fields["sessions"].type == "array" and fields["sessions"].csv_delimiter == "|"
    assert fields["phone"].required is False            # one sample row has none
    assert any("no ranges" in s for s in result.report.skipped)
    assert any("registration_id: read as" in g for g in result.report.guesses)


def test_template_data_generates():
    schema = import_schema(sample("event_registration.template.csv")).schema
    cfg = Config.model_validate({"config_id": "t", "schema": {"path": "x", "format": "csv_template"}, "seed": 1,
                                 "mode": "dataset", "volume": {schema.entities[0].name: 30}})
    rows = list(generate(schema, cfg, schema.entities[0].name, GenerationContext(schema, cfg)))
    assert len(rows) == 30
    assert check_rows(schema, {schema.entities[0].name: rows}, cfg) == []


# ---- detection and clear errors ------------------------------------------------------------------

def test_format_is_detected_from_content_and_text_input_works():
    for name, kind in [("retail_orders.sql", "sql_ddl"), ("retail_orders.canonical.json", "canonical_json"),
                       ("shipment_event.v1.schema.json", "json_schema"), ("appointments.openapi.yaml", "openapi"),
                       ("event_registration.data_dictionary.csv", "csv_dictionary"),
                       ("event_registration.template.csv", "csv_template")]:
        assert detect_format(sample(name).read_text(encoding="utf-8")) == kind, name
    text = sample("shipment_event.v1.schema.json").read_text(encoding="utf-8")
    assert import_schema(text).schema.entities[0].name == "shipment_event"


def test_unknown_text_says_which_formats_are_supported():
    with pytest.raises(SchemaImportError, match="CSV data dictionary"):
        import_schema("just some words")


def fails(text, match):
    with pytest.raises(SchemaImportError, match=match):
        import_schema(text)


def test_unsupported_documents_are_refused_clearly():
    """Swagger 2, broken YAML, external or recursive refs and property-less objects each give a clear error."""
    recursive = {"type": "object", "properties": {"child": {"$ref": "#/$defs/node"}},
                 "$defs": {"node": {"type": "object", "properties": {"child": {"$ref": "#/$defs/node"}}}}}
    for text, match in [
        ("swagger: '2.0'\ninfo: {title: x, version: '1'}\npaths: {}\n", "Swagger 2.0"),
        ("openapi: 3.0.3\ninfo: [unclosed\n", r"\(yaml\)"),
        (json.dumps({"$schema": "x", "type": "object", "properties": {"a": {"$ref": "other.json#/x"}}}), "outside this file"),
        (json.dumps(recursive), "recursive"),
        (json.dumps({"type": "object", "properties": {"blob": {"type": "object"}}}), "no 'properties'"),
    ]:
        fails(text, match)


def test_json_schema_details():
    doc = {"title": "Thing 2.1.0", "type": "object", "required": ["a", "b", "ghost"], "properties": {
        "a": {"type": "integer", "exclusiveMinimum": 0, "maximum": 9},
        "b": {"type": ["string", "null"], "format": "hostname"},
        "c": {"type": "number", "multipleOf": 0.01, "minimum": 0, "maximum": 5},
        "d": {"type": "string", "const": "X"}}}
    result = import_schema(json.dumps(doc), entity_name="things")
    f = {x.name: x for x in result.schema.entities[0].fields}
    assert (f["a"].min, f["a"].max) == (1, 9)             # exclusive minimum 0 on an integer is 1
    assert f["b"].required is False and f["b"].type == "string"   # null allowed -> optional
    assert f["c"].scale == 2
    assert f["d"].enum == ["X"] and f["d"].type == "category"
    assert result.schema.schema_version == "2.1.0"
    assert any("hostname" in s for s in result.report.skipped)
    assert any("ghost" in s for s in result.report.skipped)


def test_defs_become_entities():
    doc = {"$defs": {"Order": {"type": "object", "properties": {"order_id": {"type": "integer"}}},
                     "LineItem": {"type": "object", "properties": {"sku": {"type": "string"}}}}}
    result = import_schema(json.dumps(doc))
    assert [e.name for e in result.schema.entities] == ["order", "line_item"]
    assert any("relationships" in s for s in result.report.skipped)


def test_data_dictionary_errors_name_the_row():
    for text, match in [
        ("field_name,data_type\n,string\n", "field_name is empty"),
        ("field_name,data_type\na,string\na,string\n", "appears twice"),
        ("field_name,data_type\na,blob\n", "not one of"),
        ("field_name,data_type\na,category\n", "needs allowed_values"),
        ("field_name,data_type,min_value\na,integer,abc\n", "not a number"),
        ("field_name,data_type,required\na,string,maybe\n", "not true or false"),
        ("field_name,data_type,min_length\na,string,-1\n", "not a whole number"),
        ("field_name,data_type\na,object\n", "nested fields"),
    ]:
        fails(text, match)


def test_data_dictionary_lists_every_problem_at_once():
    with pytest.raises(SchemaImportError) as caught:
        import_schema("field_name,data_type,required\na,blob,maybe\nb,string,x\n")
    assert len(caught.value.problems) == 2 and all(p.startswith("row ") for p in caught.value.problems)


def test_data_dictionary_semicolon_and_aliases():
    result = import_schema("field_name;data_type;required\nn;int;yes\nok;bool;no\n", entity_name="t")
    f = {x.name: x for x in result.schema.entities[0].fields}
    assert f["n"].type == "integer" and f["n"].required and f["ok"].type == "boolean"
    assert any("'int' read as 'integer'" in g for g in result.report.guesses)


def test_template_without_rows_is_refused():
    fails("a,b,c\n", "at least one row")


def test_rule_text_forms():
    doc = {"openapi": "3.0.0", "info": {"title": "T", "version": "1.0.0"}, "paths": {"/x": {"post": {
        "requestBody": {"content": {"application/json": {"schema": {"$ref": "#/components/schemas/X"}}}},
        "responses": {}}}},
        "components": {"schemas": {"X": {"type": "object", "properties": {
            "a": {"type": "string", "format": "date"}, "b": {"type": "string", "format": "date"}},
            "x-rules": [{"id": "R01", "rule": "a is on or after b"}, {"id": "R02", "rule": "a - b <= 90 minutes"},
                        {"id": "R03", "rule": "something vague"}]}}}}
    result = import_schema(json.dumps(doc))
    got = {r.rule_id: r for r in result.schema.rules}
    assert (got["R01"].left, got["R01"].operator, got["R01"].right) == ("a", ">=", "b")
    assert got["R02"].type == "max_duration_minutes" and got["R02"].value == 90
    assert "R03" not in got and any(s.startswith("R03") for s in result.report.skipped)

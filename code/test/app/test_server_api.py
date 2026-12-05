"""API server: samples, catalog, import with the privacy gate, previews, runs (all four modes), results, errors."""

import json
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from synthforge.api import jobs as jobs_module
from synthforge.api.app import create_app

SCHEMAS = Path(__file__).resolve().parents[2] / "frontend" / "src" / "fixtures" / "sample" / "schemas"


@pytest.fixture(scope="module")
def client(tmp_path_factory):
    jobs_module.RUNS_DIR = tmp_path_factory.mktemp("runs")
    return TestClient(create_app(store_dir=tmp_path_factory.mktemp("configs")))


def payload(client, mode):
    schema = client.get(f"/api/samples/{mode}/schema").json()
    return {"mode": mode, "schema": schema, "scenario": client.get(f"/api/samples/{mode}/scenario").json()}


def wait(client, run_id, seconds=120):
    for _ in range(seconds * 4):
        status = client.get(f"/api/runs/{run_id}/status").json()
        if status["state"] != "running":
            return status
        time.sleep(0.25)
    raise AssertionError("run did not finish")


# ---- basics ------------------------------------------------------------------------------------

def test_health_and_root(client):
    assert client.get("/health").json() == {"status": "ok"}
    assert client.get("/").status_code == 200


def test_catalog_has_defects_and_nine_profiles(client):
    body = client.get("/api/catalog").json()
    assert len(body["defects"]) == 30 and len(body["profiles"]) == 9  # 22 from the organisers + 8 API-mode extras
    assert {"defect_id", "name", "class"} <= set(body["defects"][0])


@pytest.mark.parametrize("mode", ["etl", "pipeline", "api", "form"])
def test_every_mode_has_a_sample_schema_and_scenario(client, mode):
    schema = client.get(f"/api/samples/{mode}/schema").json()
    scenario = client.get(f"/api/samples/{mode}/scenario").json()
    assert schema["entities"] and scenario["volume"] and scenario["formats"]
    assert {"profileId", "seed", "badPct", "defects", "dateFrom", "dateTo"} <= set(scenario)


@pytest.mark.parametrize("mode", ["etl", "pipeline", "api", "form"])
def test_the_large_sample_has_the_same_schema_and_a_bigger_scenario(client, mode):
    small = client.get(f"/api/samples/{mode}/scenario").json()
    big = client.get(f"/api/samples/{mode}/scenario?size=big").json()
    assert sum(big["volume"].values()) > 10 * sum(small["volume"].values())
    assert big["seed"] != small["seed"]
    assert client.get(f"/api/samples/{mode}/scenario?size=huge").status_code == 404


@pytest.mark.parametrize("mode", ["api", "pipeline"])   # the other two take about a minute each
def test_the_large_sample_runs_and_passes(client, mode):
    body = {**payload(client, mode), "scenario": client.get(f"/api/samples/{mode}/scenario?size=big").json()}
    run = client.post("/api/runs", json=body).json()
    status = wait(client, run["runId"])
    assert status["state"] == "succeeded"
    report = client.get(f"/api/runs/{run['runId']}/report").json()
    assert report["summary"]["status"] == "PASS", report["problems"]
    assert report["summary"]["total_records"] > 2000, report["problems"]


def test_unknown_mode_is_a_404_with_the_error_envelope(client):
    r = client.get("/api/samples/nope/schema")
    assert r.status_code == 404 and r.json()["error"]["code"] == "sample-missing"


# ---- import ------------------------------------------------------------------------------------

def imported(client, name, text):
    return client.post("/api/schemas/import", json={"name": name, "text": text, "format": "canonical_json"}).json()


@pytest.mark.skipif(not SCHEMAS.exists(), reason="sample schemas not present")
@pytest.mark.parametrize("name,entities", [
    ("relational_etl/retail_orders.sql", 6), ("relational_etl/retail_orders.canonical.json", 6),
    ("event_pipeline/shipment_event.v1.schema.json", 1), ("api_contract/appointments.openapi.yaml", 2),
    ("web_form/event_registration.data_dictionary.csv", 1)])
def test_import_each_format(client, name, entities):
    result = imported(client, Path(name).name, (SCHEMAS / name).read_text(encoding="utf-8"))
    assert result["ok"] and len(result["schema"]["entities"]) == entities


def test_import_reports_what_it_guessed(client):
    text = (SCHEMAS / "event_pipeline/shipment_event.v1.schema.json").read_text(encoding="utf-8")
    assert any("entity named" in w for w in imported(client, "shipment_event.v1.schema.json", text)["warnings"])


@pytest.mark.parametrize("text,rule", [
    ("INSERT INTO t VALUES (1);\nCREATE TABLE t (a int);", "definitions-only"),
    ('{"schema_id": "x", "password": "hunter2hunter2"}', "no-credentials"),
])
def test_import_privacy_gate_refuses_with_a_rule(client, text, rule):
    result = imported(client, "x.sql", text)
    assert result["ok"] is False and result["rejection"]["rule"] == rule and result["rejection"]["message"]


def test_import_unreadable_schema_is_a_rejection_not_an_error(client):
    empty = json.dumps({"canonical_version": "1.0", "schema_id": "x", "schema_version": "1.0.0",
                        "entities": [{"name": "t", "primary_key": ["id"], "fields": [{"name": "name", "type": "string"}]}]})
    result = imported(client, "x.json", empty)
    assert result["ok"] is False and result["rejection"]["code"] == "cannot-import"


def test_import_bad_body_is_400(client):
    assert client.post("/api/schemas/import", json={"name": "x"}).status_code == 400


# ---- previews ----------------------------------------------------------------------------------

def test_clean_preview_has_tables_without_flags(client):
    body = client.post("/api/preview/clean", json=payload(client, "etl")).json()
    assert body["source"] == "live" and len(body["tables"]) == 6
    assert all(not r["flags"] and not r["rowFlags"] for t in body["tables"] for r in t["rows"])


@pytest.mark.parametrize("mode", ["etl", "pipeline", "api", "form"])
def test_defect_preview_flags_cells_with_their_ledger_entry(client, mode):
    body = client.post("/api/preview/defects", json=payload(client, mode)).json()
    flags = [f for t in body["tables"] for r in t["rows"] for f in r["flags"].values()]
    assert flags and sum(body["counts"].values()) >= len(flags)
    assert {"ledgerId", "class", "defectId", "defectName", "field", "original", "injected", "expectedCheck",
            "explanation"} <= set(flags[0])


def test_pipeline_defects_without_a_row_are_findings(client):
    body = client.post("/api/preview/defects", json=payload(client, "pipeline")).json()
    assert {"MISSING_BATCH", "VOLUME_SPIKE"} <= {f["defectId"] for f in body["findings"]}


def test_preview_uses_the_users_changes(client):
    request = payload(client, "etl")
    request["scenario"]["defects"] = []
    request["scenario"]["entityMix"] = {}
    request["scenario"]["badPct"] = request["scenario"]["anomalyPct"] = 0
    body = client.post("/api/preview/defects", json=request).json()
    assert body["counts"] == {"bad": 0, "anomaly": 0, "boundary_valid": 0} and body["tables"] == []


def test_defect_preview_reports_requested_planned_and_injected_per_entity(client):
    """A percentage no rule can spend is reported with a reason, never silently dropped."""
    request = payload(client, "etl")
    sc = request["scenario"]
    rule = {k: v for k, v in sc["defects"][0].items() if k not in ("count", "pct")}  # one weighted rule on one entity
    sc.update(defects=[rule], entityMix={}, badPct=20, anomalyPct=0, boundaryPct=0)
    body = client.post("/api/preview/defects", json=request).json()
    budget = body["budget"]
    assert budget and all({"entity", "class", "requested", "planned", "injected", "reason"} <= set(b) for b in budget)
    assert all(b["injected"] <= b["planned"] <= b["requested"] or b["planned"] >= b["requested"] for b in budget)
    unspent = [b for b in budget if b["planned"] < b["requested"]]
    assert unspent, "20% bad on entities without a rule must show up as unspent"
    assert all(b["entity"] != rule["entity"] for b in unspent) and all(b["reason"] for b in unspent)
    assert any("Quality mix" in n for n in body["notes"])
    spent = next(b for b in budget if b["entity"] == rule["entity"])
    assert spent["planned"] == spent["requested"] and spent["reason"] == ""


def test_bad_request_and_bad_schema(client):
    assert client.post("/api/preview/clean", json={"mode": "etl"}).status_code == 400
    request = payload(client, "etl")
    request["schema"]["entities"][0]["fields"] = []
    r = client.post("/api/preview/clean", json=request)
    assert r.status_code == 422 and r.json()["error"]["code"] in ("invalid-schema", "invalid-scenario")


def test_too_many_deliberate_rows_is_a_clear_422(client):
    request = payload(client, "etl")
    request["scenario"]["defects"][0]["count"] = 10_000
    r = client.post("/api/preview/defects", json=request)
    assert r.status_code == 422 and r.json()["error"]["message"]


# ---- runs --------------------------------------------------------------------------------------

@pytest.fixture(scope="module", params=["etl", "pipeline", "api", "form"])
def finished(client, request):
    run = client.post("/api/runs", json=payload(client, request.param)).json()["runId"]
    assert wait(client, run)["state"] == "succeeded"
    return request.param, run


def test_run_status_when_done(client, finished):
    _, run = finished
    status = client.get(f"/api/runs/{run}/status").json()
    assert status["progress"] == 1 and all(s["state"] == "done" for s in status["stages"]) and status["simulated"] is False


def test_results_have_files_tables_ledger_and_pass_the_validator(client, finished):
    mode, run = finished
    body = client.get(f"/api/runs/{run}").json()
    assert body["source"] == "live" and body["summary"]["status"] == "PASS"
    assert body["summary"]["missed_defects"] == 0 and body["summary"]["unexplained_findings"] == 0
    assert body["tables"] and body["ledger"] and body["zipUrl"]
    kinds = {f["kind"] for f in body["files"]}
    assert {"data", "ledger", "manifest", "report", "config"} <= kinds
    assert all(len(f["sha256"]) == 64 for f in body["files"] if f["kind"] == "data")


def test_report_has_the_keys_the_ui_needs(client, finished):
    _, run = finished
    report = client.get(f"/api/runs/{run}/report").json()
    assert {"requested"} <= set(report["volume"][0]) and {"requested_rows"} <= set(report["defects_by_type"][0])
    assert {"class"} <= set(report["checks"][0]) and "reproducibility" in report
    assert all("violations_expected" in r for r in report["rule_conformance"] + report["referential_integrity"])


def test_files_and_zip_download(client, finished):
    _, run = finished
    first = client.get(f"/api/runs/{run}").json()["files"][0]["fileId"]
    got = client.get(f"/api/runs/{run}/files/{first}").json()
    assert got["filename"] and got["content"]
    assert client.get(f"/api/runs/{run}/zip").content[:2] == b"PK"
    assert client.get(f"/api/runs/{run}/files/nope").status_code == 404


def test_same_scenario_gives_identical_files(client):
    first = client.post("/api/runs", json=payload(client, "form")).json()["runId"]
    second = client.post("/api/runs", json=payload(client, "form")).json()["runId"]
    wait(client, first), wait(client, second)
    hashes = lambda run: {f["name"]: f["sha256"] for f in client.get(f"/api/runs/{run}").json()["files"] if f["kind"] == "data"}
    assert hashes(first) == hashes(second) and hashes(first)


def test_unknown_run_and_unfinished_run(client):
    assert client.get("/api/runs/run-nope/status").status_code == 404
    run = client.post("/api/runs", json=payload(client, "pipeline")).json()["runId"]
    early = client.get(f"/api/runs/{run}")
    assert early.status_code in (200, 409)
    wait(client, run)


def test_cancel_stops_a_run(client):
    run = client.post("/api/runs", json=payload(client, "etl")).json()["runId"]
    assert client.post(f"/api/runs/{run}/cancel").status_code == 200
    assert wait(client, run)["state"] in ("cancelled", "succeeded")  # a very fast run may finish first


def test_report_requested_volume_counts_planted_duplicates(finished, client):
    mode, run = finished
    report = client.get(f"/api/runs/{run}/report").json()
    assert all(v["requested"] == v["generated"] for v in report["volume"]), report["volume"]


def test_pipeline_report_lists_batch_findings(finished, client):
    mode, run = finished
    if mode != "pipeline":
        pytest.skip("pipeline only")
    found = {b["check"]: b["class"] for b in client.get(f"/api/runs/{run}/report").json()["batch_findings"]}
    assert found == {"checkpoint_continuity": "fail", "volume_profile": "flag", "distribution_drift": "flag",
                     "timestamp_continuity": "flag"}


def test_partition_files_are_named_by_batch(finished, client):
    mode, run = finished
    if mode != "pipeline":
        pytest.skip("pipeline only")
    names = [f["name"] for f in client.get(f"/api/runs/{run}").json()["files"] if "part-" in f["name"]]
    assert len(names) == len(set(names)) == 11 and all("hour=" in n for n in names)


def test_api_mode_rows_are_valid_plus_invalid_cases(client):
    """The UI counts rows as everything; the sample's 13 invalid cases must fit, and the numbers round-trip."""
    request = payload(client, "api")
    rows = request["scenario"]["volume"]["booking_request"]
    assert rows >= 14
    assert client.post("/api/preview/defects", json=request).status_code == 200
    request["scenario"]["volume"]["booking_request"] = rows + 5          # five more valid requests
    run = client.post("/api/runs", json=request).json()["runId"]
    assert wait(client, run)["state"] == "succeeded"
    assert client.get(f"/api/runs/{run}").json()["summary"]["status"] == "PASS"


def test_api_mode_with_too_few_rows_is_refused(client):
    request = payload(client, "api")
    request["scenario"]["volume"]["booking_request"] = 3
    r = client.post("/api/preview/clean", json=request)
    assert r.status_code == 422 and "raise the number of rows" in r.json()["error"]["message"]


DESIGNED = {
    "canonical_version": "1.0", "schema_id": "designed", "schema_version": "1.0.0", "title": "Designed in the UI", "description": "",
    "entities": [
        {"name": "projects", "primary_key": ["project_id"], "fields": [
            {"name": "project_id", "type": "string", "required": True, "pattern": "^PRJ-[0-9]{4}$"},
            {"name": "starts", "type": "date", "required": True, "min": "2026-01-01", "max": "2026-06-30"},
            {"name": "ends", "type": "date", "required": True, "min": "2026-01-01", "max": "2026-12-31"},
            {"name": "status", "type": "category", "required": True, "enum": ["OPEN", "CLOSED"]},
            {"name": "closed_note", "type": "string", "required": False, "max_length": 40},
            {"name": "total", "type": "decimal", "required": True, "min": 0, "max": 100000, "scale": 2}]},
        {"name": "tasks", "primary_key": ["task_id"], "fields": [
            {"name": "task_id", "type": "string", "required": True, "pattern": "^TSK-[0-9]{5}$"},
            {"name": "project_id", "type": "string", "required": True},
            {"name": "hours", "type": "integer", "required": True, "min": 1, "max": 40},
            {"name": "rate", "type": "decimal", "required": True, "min": 10, "max": 90, "scale": 2},
            {"name": "cost", "type": "decimal", "required": True, "min": 0, "max": 100000, "scale": 2}]}],
    "relationships": [{"relationship_id": "REL01", "parent": "projects", "child": "tasks", "parent_key": ["project_id"],
                       "child_key": ["project_id"], "cardinality": "one_to_many", "optional_parent": False, "description": "tasks belong to a project."}],
    "rules": [
        {"rule_id": "R01", "entity": "projects", "type": "compare", "left": "ends", "operator": ">=", "right": "starts", "description": "ends is on or after starts."},
        {"rule_id": "R02", "entity": "tasks", "type": "derived_product", "target": "cost", "operands": ["hours", "rate"], "description": "cost equals hours x rate."},
        {"rule_id": "R03", "entity": "projects", "type": "derived_sum", "target": "total", "relationship": "REL01", "child_field": "cost", "description": "total is the sum of task costs."},
        {"rule_id": "R04", "entity": "projects", "type": "conditional_required", "field": "closed_note", "when": {"field": "status", "in": ["CLOSED"]}, "otherwise": "must_be_empty", "description": "a closed project has a note."}],
}
SCENARIO = {"profileId": "valid", "seed": "7", "volume": {"projects": 8, "tasks": 24}, "badPct": 0, "anomalyPct": 0, "boundaryPct": 0,
            "entityMix": {}, "defects": [], "formats": ["csv", "json"], "dateFrom": "2026-01-01", "dateTo": "2026-12-31"}


def test_a_schema_designed_with_a_relationship_and_rules_generates_and_validates(client):
    """What the schema designer produces (a foreign key, a compare, a product, a sum and a conditional rule) runs end to end."""
    request = {"mode": "etl", "schema": DESIGNED, "scenario": SCENARIO}
    assert client.post("/api/preview/clean", json=request).status_code == 200
    run = client.post("/api/runs", json=request).json()["runId"]
    assert wait(client, run)["state"] == "succeeded"
    summary = client.get(f"/api/runs/{run}").json()["summary"]
    assert summary["status"] == "PASS" and summary["total_records"] == 8 + 24
    report = client.get(f"/api/runs/{run}/report").json()
    assert {r["rule_id"] for r in report["rule_conformance"]} == {"R01", "R02", "R03", "R04"}
    assert [r["relationship_id"] for r in report["referential_integrity"]] == ["REL01"]


def test_a_designed_schema_with_a_broken_relationship_is_a_clear_422(client):
    bad = json.loads(json.dumps(DESIGNED))
    bad["relationships"][0]["child_key"] = ["nope"]
    r = client.post("/api/preview/clean", json={"mode": "etl", "schema": bad, "scenario": SCENARIO})
    assert r.status_code == 422 and r.json()["error"]["code"] == "invalid-schema"


def test_a_distribution_set_in_the_scenario_shapes_the_data(client):
    request = payload(client, "etl")
    dists = request["scenario"]["distributions"]
    assert {"books.genre", "books.daily_fee"} <= {d["key"] for d in dists}      # the sample's own distributions are listed
    request["scenario"]["distributions"] = [d for d in dists if d["key"] != "books.genre"] + [
        {"key": "books.genre", "type": "weighted", "weights": {"FICTION": 1}}]
    body = client.post("/api/preview/clean", json=request).json()
    books = next(t for t in body["tables"] if t["entity"] == "books")
    assert books["rows"] and {r["cells"]["genre"] for r in books["rows"]} == {"FICTION"}


def test_removing_a_distribution_in_the_scenario_removes_it_from_the_run(client):
    request = payload(client, "etl")
    request["scenario"]["distributions"] = [d for d in request["scenario"]["distributions"] if d["key"] != "books.genre"]
    body = client.post("/api/preview/clean", json=request).json()
    books = next(t for t in body["tables"] if t["entity"] == "books")
    assert len({r["cells"]["genre"] for r in books["rows"]}) > 1                  # no longer forced to one value


def test_a_distribution_that_cannot_work_is_a_clear_422(client):
    request = payload(client, "etl")
    request["scenario"]["distributions"] = [{"key": "books.daily_fee", "type": "normal", "mean": 1, "stddev": -2}]
    r = client.post("/api/preview/clean", json=request)
    assert r.status_code == 422 and "stddev" in r.json()["error"]["message"]
    request["scenario"]["distributions"] = [{"key": "books.nope", "type": "uniform"}]
    r = client.post("/api/preview/clean", json=request)
    assert r.status_code == 422 and "no such field" in r.json()["error"]["message"]


# ---- saved configurations, rerun and compare ------------------------------------------------------

def save(client, name="Demo", mode="form", **extra):
    body = payload(client, mode)
    r = client.post("/api/configs", json={"name": name, "mode": mode, "schema": body["schema"], "scenario": body["scenario"], **extra})
    assert r.status_code == 200, r.text
    return r.json(), body


def test_save_list_open_version_clone_delete(client):
    saved, body = save(client, "Registration demo")
    assert saved["version"] == 1 and "schema" not in saved
    assert any(c["id"] == saved["id"] and c["name"] == "Registration demo" for c in client.get("/api/configs").json()["configs"])
    opened = client.get(f"/api/configs/{saved['id']}").json()
    assert opened["scenario"] == body["scenario"] and opened["mode"] == "form"

    body["scenario"]["seed"] = "777"
    v2 = client.post("/api/configs", json={"id": saved["id"], "name": "Registration demo", "mode": "form", "schema": body["schema"],
                                           "scenario": body["scenario"], "note": "new seed"}).json()
    assert v2["version"] == 2
    assert [v["version"] for v in client.get(f"/api/configs/{saved['id']}/versions").json()["versions"]] == [1, 2]
    assert client.get(f"/api/configs/{saved['id']}", params={"version": 1}).json()["scenario"]["seed"] != "777"

    copy = client.post(f"/api/configs/{saved['id']}/clone", json={"name": "Another", "version": 1}).json()
    assert copy["id"] != saved["id"] and copy["parent"]["id"] == saved["id"]
    assert client.delete(f"/api/configs/{copy['id']}").status_code == 200
    assert client.get(f"/api/configs/{copy['id']}").status_code == 404


def test_saving_an_invalid_schema_or_name_is_refused(client):
    body = payload(client, "form")
    bad = json.loads(json.dumps(body["schema"]))
    bad["entities"][0]["fields"] = []
    r = client.post("/api/configs", json={"name": "x", "mode": "form", "schema": bad, "scenario": body["scenario"]})
    assert r.status_code == 422 and r.json()["error"]["code"] == "invalid-schema"
    r = client.post("/api/configs", json={"name": " ", "mode": "form", "schema": body["schema"], "scenario": body["scenario"]})
    assert r.status_code == 422 and "name" in r.json()["error"]["message"]
    assert client.get("/api/configs/cfg-00000000").status_code == 404


def test_a_downloaded_configuration_file_can_be_imported_as_a_new_one(client):
    saved, body = save(client, "Shared", mode="etl")
    text = json.dumps(client.get(f"/api/configs/{saved['id']}").json())
    r = client.post("/api/configs/import", json={"text": text}).json()
    assert r["ok"] is True and r["id"] != saved["id"] and r["name"] == "Shared" and r["parent"]["id"] == saved["id"]
    assert client.get(f"/api/configs/{r['id']}").json()["scenario"] == body["scenario"]


def test_importing_something_that_is_not_a_configuration_is_explained(client):
    assert client.post("/api/configs/import", json={"text": "{oops"}).json()["rejection"]["rule"] == "parse"
    r = client.post("/api/configs/import", json={"text": json.dumps({"hello": 1})})
    assert r.status_code == 422 and r.json()["error"]["code"] == "bad-config-file"
    secret = json.dumps({"format": "synthforge-config", "note": "password = hunter2hunter2"})
    assert client.post("/api/configs/import", json={"text": secret}).json()["rejection"]["rule"] == "no-credentials"


def test_rerun_with_the_same_seed_writes_identical_files(client):
    first = client.post("/api/runs", json=payload(client, "form")).json()["runId"]
    wait(client, first)
    again = client.post(f"/api/runs/{first}/rerun", json={}).json()
    assert again["rerunOf"] == first and again["varied"] is False
    assert wait(client, again["runId"])["state"] == "succeeded"
    same = client.get(f"/api/runs/{first}/compare/{again['runId']}").json()
    assert same["identical"] is True and same["different"] == 0 and same["same"] >= 2 and same["seedA"] == same["seedB"]


def test_rerun_with_another_seed_changes_the_data(client):
    first = client.post("/api/runs", json=payload(client, "form")).json()["runId"]
    wait(client, first)
    varied = client.post(f"/api/runs/{first}/rerun", json={"seed": "99999"}).json()
    assert varied["varied"] is True
    assert wait(client, varied["runId"])["state"] == "succeeded"
    diff = client.get(f"/api/runs/{first}/compare/{varied['runId']}").json()
    assert diff["identical"] is False and diff["different"] >= 1 and diff["seedB"] == "99999"
    assert client.get(f"/api/runs/{varied['runId']}/report").json()["summary"]["status"] == "PASS"


def test_compare_needs_finished_runs(client):
    assert client.get("/api/runs/run-nope/compare/run-nope2").status_code == 404


def test_web_form_settings_round_trip_between_scenario_and_config():
    from synthforge.api.samples import base_config
    from synthforge.api.scenario import build_config, scenario_from_config
    from synthforge.api.samples import sample_schema

    schema = sample_schema("form")
    base = base_config("form")
    scenario = scenario_from_config(base, schema)
    assert "boundaryPairs" not in scenario and "badInputs" not in scenario      # the sample sets neither
    cfg = build_config(base, schema, {**scenario, "boundaryPairs": "all", "badInputs": "within_budget"})
    assert (cfg["boundary_pairs"], cfg["bad_inputs"]) == ("all", "within_budget")
    assert scenario_from_config(cfg, schema)["boundaryPairs"] == "all"
    back = build_config(cfg, schema, {**scenario, "boundaryPairs": "auto", "badInputs": "auto"})   # "auto" removes the setting
    assert "boundary_pairs" not in back and "bad_inputs" not in back
    assert "boundary_pairs" not in build_config(base, schema, {**scenario, "boundaryPairs": "nonsense"})


def test_form_run_with_pairs_and_bad_inputs_passes_and_adds_rows(client):
    def run_form(**extra):
        body = payload(client, "form")
        body["scenario"] = {**body["scenario"], **extra}
        run = client.post("/api/runs", json=body).json()["runId"]
        assert wait(client, run)["state"] == "succeeded"
        return client.get(f"/api/runs/{run}/report").json()

    plain = run_form()
    more = run_form(boundaryPairs="all", badInputs="all")
    assert more["summary"]["status"] == "PASS", more["problems"]
    assert more["summary"]["missed_defects"] == 0
    assert more["summary"]["ledger_entries"] > plain["summary"]["ledger_entries"]


def test_api_rows_the_ui_counts_match_the_rows_in_the_run(tmp_path):
    """A counted rule adds requests, a percentage rule adds none, a boundary case adds one valid request."""
    from synthforge.api.samples import base_config, sample_schema
    from synthforge.api.scenario import build_config, scenario_from_config, volumes
    from synthforge.planner import default_stages
    from synthforge.runner import run
    from synthforge.validate import validate

    schema, base = sample_schema("api"), base_config("api")
    request = schema["entities"][0]["name"]
    field = next(f["name"] for f in schema["entities"][0]["fields"] if f["type"] == "integer")
    scenario = scenario_from_config(base, schema)
    scenario["defects"] += [{"id": "B1", "defectId": "BOUNDARY_VALUE", "entity": request, "field": field},
                            {"id": "P1", "defectId": "NULL_VALUE", "entity": request, "field": field, "pct": 5}]
    cfg = build_config(base, schema, scenario)
    shown = sum(volumes(schema, cfg).values())
    result = run(schema, cfg, tmp_path / "pack", default_stages(validate=lambda root: validate(root, schema, cfg)))
    summary = result.manifest["results"]["summary"]
    assert summary["status"] == "PASS", summary
    assert summary["total_records"] == shown


def _etl_with_unplaceable_outlier(client):
    """The UI flow of the manual check: quality mix with anomaly and boundary percentages, plus an outlier rule on a
    field that is tied to a rule (days feeds line_fee), so no row can take it."""
    body = payload(client, "etl")
    s = body["scenario"]
    s.update(badPct=10, anomalyPct=5, boundaryPct=4)
    s["defects"] = s["defects"] + [{"id": "X16", "defectId": "VALUE_OUTLIER", "entity": "loan_items", "field": "days"}]
    return body


def test_defect_preview_says_which_rules_could_not_place_every_row(client):
    notes = client.post("/api/preview/defects", json=_etl_with_unplaceable_outlier(client)).json()["notes"]
    assert any("X16" in n and "can place 0" in n for n in notes), notes


def test_run_with_an_outlier_rule_that_placed_nothing_still_passes_and_shows_requested_versus_planted(client):
    run = client.post("/api/runs", json=_etl_with_unplaceable_outlier(client)).json()["runId"]
    assert wait(client, run)["state"] == "succeeded"
    report = client.get(f"/api/runs/{run}/report").json()
    assert report["summary"]["status"] == "PASS", report["unexplained_findings"]   # natural tail values are not flagged
    row = next(d for d in report["defects_by_type"] if d["defect_id"] == "VALUE_OUTLIER")
    assert row["requested_rows"] > 0 and row["injected_rows"] == 0
    assert "eligible" in row["reason"]                        # the engine's reason reaches the report


def test_a_boundary_rule_from_the_ui_plants_a_row_on_a_limit(client):
    """The UI sends a boundary rule with no side; the server picks the field's own limit so the row can be placed."""
    body = payload(client, "etl")
    body["scenario"]["defects"] = body["scenario"]["defects"] + [
        {"id": "X1", "defectId": "BOUNDARY_VALUE", "entity": "members", "field": "member_no"},
        {"id": "X2", "defectId": "BOUNDARY_VALUE", "entity": "books", "field": "title"}]
    run = client.post("/api/runs", json=body).json()["runId"]
    assert wait(client, run)["state"] == "succeeded"
    report = client.get(f"/api/runs/{run}/report").json()
    assert report["summary"]["status"] == "PASS", report["problems"]
    ledger = client.get(f"/api/runs/{run}").json()["ledger"]
    assert any("member_no" in str(row) and "boundary" in str(row).lower() for row in ledger), ledger[:2]
    row = next(d for d in report["defects_by_type"] if d["defect_id"] == "BOUNDARY_VALUE")
    assert row["requested_rows"] == row["injected_rows"] == row["detected_rows"] > 0   # shown as planted, nothing to catch


def _uploaded_pipeline(client, defects):
    """The pipeline sample's schema with one entity renamed, so the server treats it as an uploaded schema."""
    body = payload(client, "pipeline")
    text = json.dumps(body["schema"]).replace("shipment_events", "parcel_events")
    body["schema"] = json.loads(text)
    body["scenario"] = json.loads(json.dumps(body["scenario"]).replace("shipment_events", "parcel_events"))
    body["scenario"]["defects"] = defects
    body["scenario"].update(badPct=0, anomalyPct=0, boundaryPct=0)
    return body


def test_an_uploaded_pipeline_schema_gets_the_checks_a_spike_gap_and_shift_need(client):
    rules = [{"id": "S1", "defectId": "VOLUME_SPIKE", "entity": "parcel_events"},
             {"id": "S2", "defectId": "TIMESTAMP_GAP", "entity": "parcel_events"},
             {"id": "S3", "defectId": "DISTRIBUTION_SHIFT", "entity": "parcel_events"}]
    run = client.post("/api/runs", json=_uploaded_pipeline(client, rules)).json()["runId"]
    assert wait(client, run)["state"] == "succeeded"
    report = client.get(f"/api/runs/{run}/report").json()
    assert report["summary"]["status"] == "PASS", (report["problems"], report["unexplained_findings"])
    assert {d["defect_id"] for d in report["defects_by_type"] if d["injected_rows"]} == {"VOLUME_SPIKE", "TIMESTAMP_GAP", "DISTRIBUTION_SHIFT"}


def test_a_batch_chosen_in_the_ui_is_where_the_pipeline_defect_lands(client):
    body = payload(client, "pipeline")
    entity = body["scenario"]["defects"][0]["entity"]
    body["scenario"]["defects"] = [{"id": "S1", "defectId": "VOLUME_SPIKE", "entity": entity, "batch": 7}]
    body["scenario"].update(badPct=0, anomalyPct=0, boundaryPct=0)
    run = client.post("/api/runs", json=body).json()["runId"]
    assert wait(client, run)["state"] == "succeeded"
    ledger = client.get(f"/api/runs/{run}").json()["ledger"]
    assert len(ledger) == 1 and ledger[0]["record_ref"] == "CP-000208", ledger   # the sample's checkpoints start at 201
    assert client.get(f"/api/runs/{run}/report").json()["summary"]["status"] == "PASS"


def test_the_built_web_app_is_served_and_talks_to_the_backend(client):
    """The Docker image has no Node: the UI served at / is the committed build, in live mode (it calls /api/runs)."""
    import re
    page = client.get("/").text
    bundle = re.search(r'assets/index-[\w-]+\.js', page).group(0)
    script = client.get("/" + bundle)
    assert script.status_code == 200 and "runs/" in script.text and "Test at a large volume" in script.text

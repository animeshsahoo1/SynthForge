"""SynthForge API server (FastAPI). The UI in ``static/`` talks to the ``/api`` routes; see code/frontend/API_INTEGRATION.md."""

from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any

from fastapi import APIRouter, FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import ValidationError

from synthforge.generate import ConfigError
from synthforge.model import Config, Schema
from synthforge.privacy import check_upload
from synthforge.schema_service import SchemaImportError, import_schema
from synthforge.schema_service import load_canonical

from synthforge.store import FILE_FORMAT, ConfigStore, StoreError

from . import previews
from .report import ui_report
from .jobs import Jobs
from .paths import data_dir
from .results import file_table, mime, output_dir, read_ledger, results
from . import dbload, deliver
from .samples import MODES, SampleMissing, base_config, sample_schema
from .scenario import build_config, catalog, main_entity, profiles, scenario_from_config, volumes

STATIC = Path(__file__).parent / "static"
STORE_DIR = data_dir("SYNTHFORGE_STORE_DIR", "synthforge_configs")
MODE_OF = {"etl": "dataset", "form": "dataset", "pipeline": "pipeline", "api": "api"}
BLOCK_ORDER = {"credential": 0, "label": 1, "size_limit": 2, "encoding": 3}  # the clearest reason first
RULE_OF_CHECK = {"credential": "no-credentials", "label": "no-confidential-labels", "size_limit": "upload-size-limit",
                 "parse": "parse", "encoding": "parse", "not_a_data_dictionary": "definitions-only"}


class ApiProblem(Exception):
    def __init__(self, status: int, code: str, message: str, details: Any = None):
        self.status, self.code, self.message, self.details = status, code, message, details


def problem(status: int, code: str, message: str, details: Any = None) -> JSONResponse:
    return JSONResponse({"error": {"code": code, "message": message, "details": details}}, status_code=status)


# ---- request helpers ------------------------------------------------------------------------------

def _body(body: Any) -> tuple[str, dict, dict]:
    if not isinstance(body, dict) or body.get("mode") not in MODES or not isinstance(body.get("schema"), dict) \
            or not isinstance(body.get("scenario"), dict):
        raise ApiProblem(400, "bad-request", "Expected {mode: etl|pipeline|api|form, schema, scenario}.")
    return body["mode"], body["schema"], body["scenario"]


def _skeleton(mode: str, schema: dict) -> dict:
    """A base config for a schema that is not the mode's sample: nothing but defaults."""
    first = schema["entities"][0]["name"]
    cfg: dict[str, Any] = {"config_id": f"{schema.get('schema_id', 'custom')}-custom", "config_version": "1.0.0",
                           "mode": MODE_OF[mode], "schema": {"path": "uploaded", "format": "canonical_json"}, "seed": 1,
                           "profile": "valid", "outputs": {"formats": ["csv", "json", "jsonl", "sql_insert"]}}
    if mode == "pipeline":
        stream = next((e["name"] for e in schema["entities"] if e.get("stream")), first)
        cfg["pipeline"] = {"stream": stream, "start": "2026-11-24T00:00:00Z", "batches": 12, "batch_minutes": 60,
                           "events_per_batch": 40, "events_minute_window": [0, 50], "shipments": 60,
                           "allowed_lateness_minutes": 60, "checkpoint_start": 101,
                           "partitioning": "ingest_date=YYYY-MM-DD/hour=HH/part-00000.jsonl", "checkpoint_log": "_checkpoints.jsonl"}
        cfg["outputs"]["formats"] = ["jsonl"]
    elif mode == "api":
        cfg["api"] = {"endpoint": f"POST /v1/{first}", "valid_cases": 10}
    return cfg


def _base(mode: str, schema: dict) -> dict:
    """The mode's sample config when the schema is that sample (edited or not); a plain skeleton otherwise."""
    try:
        sample = sample_schema(mode)
        names = {e["name"] for e in sample["entities"]}
        if names == {e["name"] for e in schema.get("entities", [])}:
            return base_config(mode)
    except SampleMissing:
        pass
    return _skeleton(mode, schema)


def _prepare(body: Any) -> tuple[str, dict, dict]:
    """(mode, schema dict, config dict) from a preview or run request; 422 for a schema or plan that cannot run."""
    mode, schema, scenario = _body(body)
    try:
        schema = load_canonical(schema).model_dump(mode="json", exclude_none=True, exclude_defaults=False)
        config = build_config(_base(mode, schema), schema, scenario)
        Config.model_validate(config)
        _preflight(schema, config, scenario)
    except SchemaImportError as exc:
        raise ApiProblem(422, "invalid-schema", "The schema is not valid.", exc.problems)
    except (ValidationError, ConfigError, ValueError, KeyError) as exc:
        raise ApiProblem(422, "invalid-scenario", _message(exc), getattr(exc, "problems", None))
    return mode, schema, config


def _preflight(schema: dict, config: dict, scenario: dict) -> None:
    """Refuse a plan that wants more deliberate rows in an entity than the entity has (one defect per row)."""
    if config.get("mode") == "api":
        api = config.get("api") or {}
        need = [("rows", api.get("valid_cases", 0)), ("response rows", (api.get("response_contract_cases") or {}).get("valid", 0))]
        if need[0][1] < 1:
            raise ApiProblem(422, "too-many-defects", "The invalid cases use up every row; raise the number of rows "
                             "(valid requests are rows minus defects).")
        return
    if config.get("mode", "dataset") != "dataset":
        return
    rows = volumes(schema, config)
    wanted: dict[str, int] = {}
    for rule in config.get("defects", []):
        entity = (rule.get("target") or {}).get("entity")
        if entity in rows:
            n = rule["count"] if rule.get("count") is not None else int(rows[entity] * float(rule.get("percentage") or 0) / 100 + 0.5)
            wanted[entity] = wanted.get(entity, 0) + n
    over = [f"{e}: {n} deliberate rows asked for, but it has {rows[e]} rows (one defect per row)" for e, n in wanted.items() if n > rows[e]]
    if over:
        raise ApiProblem(422, "too-many-defects", "; ".join(over), over)


def _message(exc: Exception) -> str:
    if isinstance(exc, ValidationError):
        return "; ".join(f"{'.'.join(map(str, e['loc']))}: {e['msg']}" for e in exc.errors()[:5])
    return str(exc) or type(exc).__name__


def _run_guard(fn, *args):
    try:
        return fn(*args)
    except ConfigError as exc:
        raise ApiProblem(422, "invalid-scenario", _message(exc), getattr(exc, "problems", None))
    except (ValueError, KeyError, NotImplementedError) as exc:
        raise ApiProblem(422, "cannot-plan", _message(exc))


# ---- app ------------------------------------------------------------------------------------------

def create_app(store_dir: Path | None = None) -> FastAPI:
    app = FastAPI(title="SynthForge", version="1.0.0")
    jobs = Jobs()
    deliveries = deliver.Deliveries()
    store = ConfigStore(store_dir or STORE_DIR)
    api = APIRouter(prefix="/api")

    @app.exception_handler(ApiProblem)
    async def _api_problem(_: Request, exc: ApiProblem):
        return problem(exc.status, exc.code, exc.message, exc.details)

    @app.exception_handler(HTTPException)
    async def _http(_: Request, exc: HTTPException):
        return problem(exc.status_code, "not-found" if exc.status_code == 404 else "http-error", str(exc.detail))

    @app.exception_handler(RequestValidationError)
    async def _invalid(_: Request, exc: RequestValidationError):
        return problem(422, "bad-request", "The request is not valid JSON of the expected shape.", exc.errors()[:5])

    @app.exception_handler(Exception)
    async def _crash(_: Request, exc: Exception):
        return problem(500, "server-error", f"{type(exc).__name__}: {exc}")

    @app.get("/health")
    def health():
        return {"status": "ok"}

    # -- samples and catalog ----------------------------------------------------------------------
    def _sample(mode: str, size: str = "small"):
        try:
            return base_config(mode, size), sample_schema(mode)
        except SampleMissing as exc:
            raise ApiProblem(404, "sample-missing", str(exc))

    @api.get("/samples/{mode}/schema")
    def sample_schema_route(mode: str):
        return _sample(mode)[1]

    @api.get("/samples/{mode}/scenario")
    def sample_scenario(mode: str, size: str = "small"):
        config, schema = _sample(mode, size)
        return _run_guard(scenario_from_config, config, schema)

    @api.get("/catalog")
    def get_catalog():
        return {**catalog(), "profiles": profiles()}

    # -- import -----------------------------------------------------------------------------------
    @api.post("/schemas/import")
    def import_route(body: dict):
        text, name = body.get("text"), str(body.get("name") or "schema")
        if not isinstance(text, str):
            raise ApiProblem(400, "bad-request", "Expected {name, text, format}.")
        gate = check_upload(text, name)
        blocking = sorted((i for i in gate.issues if i.severity == "block"), key=lambda i: BLOCK_ORDER.get(i.check, 9))
        if blocking:
            i = blocking[0]
            return {"ok": False, "rejection": {
                "code": i.check, "message": i.message, "rule": RULE_OF_CHECK.get(i.check, "definitions-only"),
                **({"location": f"line {i.line}"} if i.line else {})}}
        try:
            result = import_schema(text, schema_id=Path(name).name.split(".")[0] or None)
        except SchemaImportError as exc:
            where = exc.problems[0].split(":", 1)[0] if exc.problems else ""
            return {"ok": False, "rejection": {"code": "cannot-import", "rule": "parse", "message": "; ".join(exc.problems[:5]),
                                               **({"location": where} if where else {})}}
        schema = result.schema.model_dump(mode="json", exclude_none=True)
        warnings = [w.message for w in gate.warnings] + result.report.guesses + [f"Not imported: {s}" for s in result.report.skipped]
        return {"ok": True, "schema": schema, "warnings": warnings}

    # -- previews and runs ------------------------------------------------------------------------
    @api.post("/preview/clean")
    def preview_clean(body: dict):
        _, schema, config = _prepare(body)
        return {"source": "live", **_run_guard(previews.clean_preview, schema, config)}

    @api.post("/preview/defects")
    def preview_defects(body: dict):
        _, schema, config = _prepare(body)
        return {"source": "live", **_run_guard(previews.defect_preview, schema, config)}

    @api.post("/runs")
    def start_run(body: dict):
        mode, schema, config = _prepare(body)
        total = sum(volumes(schema, config).values())
        job = jobs.start(mode, schema, config, total, request=copy.deepcopy(body))
        return {"runId": job.id, "startedAt": int(job.started * 1000)}

    def _job(run_id: str):
        job = jobs.get(run_id)
        if job is None:
            raise ApiProblem(404, "run-not-found", f"No run {run_id!r}.")
        return job

    @api.get("/runs/{run_id}/status")
    def run_status(run_id: str):
        return _job(run_id).status()

    @api.post("/runs/{run_id}/cancel")
    def run_cancel(run_id: str):
        _job(run_id).cancel.set()
        return {}

    def _finished(run_id: str):
        job = _job(run_id)
        if job.state == "running":
            raise ApiProblem(409, "run-not-finished", "The run is still going.")
        if job.state != "succeeded":
            raise ApiProblem(409, f"run-{job.state}", job.message or f"The run {job.state}.")
        return job

    def _ui_report(job, report):
        manifest = json.loads((output_dir(job) / "manifest.json").read_text(encoding="utf-8"))
        return ui_report(report, job.config, job.schema, read_ledger(job), manifest)

    # -- load into a database (step 9) --------------------------------------------------------------
    @api.post("/db/test")
    def db_test(body: dict):
        try:
            return dbload.test_connection(body.get("target") or {})
        except dbload.LoadError as exc:
            raise ApiProblem(400, "database", str(exc))

    @api.post("/runs/{run_id}/load")
    def run_load(run_id: str, body: dict):
        job = _finished(run_id)
        try:
            return dbload.load_run(body.get("target") or {}, job.id, output_dir(job), job.schema)
        except dbload.LoadError as exc:
            raise ApiProblem(400, "database", str(exc))

    # -- deliver (step 9, pipeline and API modes) -------------------------------------------------
    @api.post("/deliver/test")
    def deliver_test(body: dict):
        try:
            return deliver.test_target(body.get("target") or {})
        except deliver.DeliveryError as exc:
            raise ApiProblem(400, "delivery", str(exc))

    @api.post("/runs/{run_id}/deliver")
    def run_deliver(run_id: str, body: dict):
        job = _finished(run_id)
        try:
            d = deliver.start(deliveries, body.get("target") or {}, job.mode, job.id, output_dir(job), job.schema)
        except deliver.DeliveryError as exc:
            raise ApiProblem(400, "delivery", str(exc))
        return {"deliveryId": d.id}

    def _delivery(delivery_id: str):
        d = deliveries.get(delivery_id)
        if d is None:
            raise ApiProblem(404, "delivery-not-found", f"No delivery {delivery_id!r}.")
        return d

    @api.get("/deliveries/{delivery_id}")
    def delivery_status(delivery_id: str):
        return _delivery(delivery_id).status()

    @api.post("/deliveries/{delivery_id}/cancel")
    def delivery_cancel(delivery_id: str):
        _delivery(delivery_id).cancel.set()
        return {}

    @api.get("/runs/{run_id}")
    def run_results(run_id: str):
        return {"source": "live", **results(_finished(run_id))}

    @api.get("/runs/{run_id}/report")
    def run_report(run_id: str):
        job = _finished(run_id)
        path = output_dir(job) / "quality_report.json"
        if not path.is_file():
            raise ApiProblem(404, "report-missing", "This run has no quality report.")
        return _ui_report(job, json.loads(path.read_text(encoding="utf-8")))

    @api.get("/runs/{run_id}/files/{file_id}")
    def run_file(run_id: str, file_id: str):
        files = file_table(_finished(run_id))
        f = files.get(file_id)
        if f is None or not Path(f["path"]).is_file():
            raise ApiProblem(404, "file-not-found", f"No file {file_id!r} in this run.")
        path = Path(f["path"])
        kind = mime(path)
        if kind.startswith(("text/", "application/json", "application/x-ndjson", "application/sql", "application/xml")):
            return {"filename": path.name, "mime": kind, "content": path.read_text(encoding="utf-8")}
        return FileResponse(path, media_type=kind, filename=path.name)

    @api.get("/runs/{run_id}/zip")
    def run_zip(run_id: str):
        job = _finished(run_id)
        if not job.zip.is_file():
            raise ApiProblem(404, "zip-missing", "This run has no ZIP.")
        return FileResponse(job.zip, media_type="application/zip", filename=f"{job.id}.zip")

    # -- rerun and compare -------------------------------------------------------------------
    @api.post("/runs/{run_id}/rerun")
    def rerun(run_id: str, body: dict | None = None):
        """Run the same request again (identical files expected), or with another seed (an intentionally varied dataset)."""
        job = _job(run_id)
        if job.request is None:
            raise ApiProblem(409, "cannot-rerun", "This run has no saved request to repeat.")
        again = copy.deepcopy(job.request)
        seed = (body or {}).get("seed")
        if seed not in (None, ""):
            again["scenario"]["seed"] = str(seed)
        mode, schema, config = _prepare(again)
        started = jobs.start(mode, schema, config, sum(volumes(schema, config).values()), request=again)
        return {"runId": started.id, "startedAt": int(started.started * 1000), "rerunOf": run_id, "varied": seed not in (None, "")}

    @api.get("/runs/{a}/compare/{b}")
    def compare(a: str, b: str):
        """Whether two finished runs wrote byte-identical files (the SHA-256 values of their manifests)."""
        left, right = _finished(a), _finished(b)
        hashes = lambda job: {o["path"]: o.get("sha256") for o in json.loads((output_dir(job) / "manifest.json").read_text(encoding="utf-8")).get("outputs", [])}
        la, lb = hashes(left), hashes(right)
        rows = [{"path": p, "a": la.get(p), "b": lb.get(p), "same": la.get(p) is not None and la.get(p) == lb.get(p)} for p in sorted(set(la) | set(lb))]
        seeds = [str((j.config or {}).get("seed")) for j in (left, right)]
        return {"a": a, "b": b, "seedA": seeds[0], "seedB": seeds[1], "identical": bool(rows) and all(r["same"] for r in rows),
                "same": sum(r["same"] for r in rows), "different": sum(not r["same"] for r in rows), "files": rows}

    # -- saved configurations ----------------------------------------------------------------
    def _storing(fn, *args, **kwargs):
        try:
            return fn(*args, **kwargs)
        except StoreError as exc:
            raise ApiProblem(404 if exc.code.endswith("not-found") else 422, exc.code, str(exc))

    def _valid_schema(schema):
        try:
            return load_canonical(schema).model_dump(mode="json", exclude_none=True)
        except SchemaImportError as exc:
            raise ApiProblem(422, "invalid-schema", "The schema is not valid.", exc.problems)

    @api.get("/configs")
    def configs_list():
        return {"configs": store.list()}

    @api.post("/configs")
    def configs_save(body: dict):
        record = _storing(store.save, body.get("name"), body.get("mode"), _valid_schema(body.get("schema") or {}), body.get("scenario"),
                          config_id=body.get("id"), note=body.get("note", ""))
        return {k: v for k, v in record.items() if k not in ("schema", "scenario")}

    @api.get("/configs/{config_id}")
    def configs_get(config_id: str, version: int | None = None):
        return _storing(store.get, config_id, version)

    @api.get("/configs/{config_id}/versions")
    def configs_versions(config_id: str):
        return {"versions": _storing(store.versions, config_id)}

    @api.post("/configs/{config_id}/clone")
    def configs_clone(config_id: str, body: dict | None = None):
        body = body or {}
        record = _storing(store.clone, config_id, body.get("name"), body.get("version"))
        return {k: v for k, v in record.items() if k not in ("schema", "scenario")}

    @api.delete("/configs/{config_id}")
    def configs_delete(config_id: str):
        _storing(store.delete, config_id)
        return {}

    @api.post("/configs/import")
    def configs_import(body: dict):
        """A configuration file made by "Download": read it as a new configuration (the privacy gate looks at it first)."""
        text = body.get("text")
        if not isinstance(text, str):
            raise ApiProblem(400, "bad-request", "Expected {text}.")
        gate = check_upload(text, "configuration.json")
        blocking = [i for i in gate.issues if i.severity == "block" and i.check != "data_shaped"]
        if blocking:
            return {"ok": False, "rejection": {"code": blocking[0].check, "message": blocking[0].message,
                                               "rule": RULE_OF_CHECK.get(blocking[0].check, "definitions-only")}}
        try:
            data = json.loads(text)
        except ValueError as exc:
            return {"ok": False, "rejection": {"code": "invalid-json", "message": f"Not valid JSON: {exc}", "rule": "parse"}}
        if not isinstance(data, dict) or data.get("format") != FILE_FORMAT:
            raise ApiProblem(422, "bad-config-file", "This is not a SynthForge configuration file.")
        data = {**data, "schema": _valid_schema(data.get("schema") or {})}
        record = _storing(store.import_file, data)
        return {"ok": True, **{k: v for k, v in record.items() if k not in ("schema", "scenario")}}

    app.include_router(api)

    if (STATIC / "index.html").is_file():
        app.mount("/", StaticFiles(directory=STATIC, html=True), name="ui")
    else:
        @app.get("/")
        def root():
            return {"name": "SynthForge", "status": "ok", "ui": "not built: copy code/frontend/dist into api/static/"}
    return app


app = create_app()

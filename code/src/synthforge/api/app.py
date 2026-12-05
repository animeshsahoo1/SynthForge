"""SynthForge API server (FastAPI). The UI in ``static/`` talks to the ``/api`` routes; see code/frontend/API_INTEGRATION.md."""

from __future__ import annotations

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

from . import previews
from .report import ui_report
from .jobs import Jobs
from .results import file_table, mime, output_dir, read_ledger, results
from .samples import MODES, SampleMissing, base_config, sample_schema
from .scenario import build_config, catalog, main_entity, profiles, scenario_from_config, volumes

STATIC = Path(__file__).parent / "static"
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

def create_app() -> FastAPI:
    app = FastAPI(title="SynthForge", version="1.0.0")
    jobs = Jobs()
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
    def _sample(mode: str):
        try:
            return base_config(mode), sample_schema(mode)
        except SampleMissing as exc:
            raise ApiProblem(404, "sample-missing", str(exc))

    @api.get("/samples/{mode}/schema")
    def sample_schema_route(mode: str):
        return _sample(mode)[1]

    @api.get("/samples/{mode}/scenario")
    def sample_scenario(mode: str):
        config, schema = _sample(mode)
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
        job = jobs.start(mode, schema, config, total)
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

    app.include_router(api)

    if (STATIC / "index.html").is_file():
        app.mount("/", StaticFiles(directory=STATIC, html=True), name="ui")
    else:
        @app.get("/")
        def root():
            return {"name": "SynthForge", "status": "ok", "ui": "not built: copy code/frontend/dist into api/static/"}
    return app


app = create_app()

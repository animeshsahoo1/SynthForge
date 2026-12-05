"""Background runs: ``run()`` on a worker thread, with stage-level progress and cancel."""

from __future__ import annotations

import os
import tempfile
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any, Mapping

from synthforge.planner import default_stages
from synthforge.runner import run
from synthforge.validate import validate

from .samples import load_drift_schema

STAGES = [("import", "Import schema"), ("generate", "Generate clean data"), ("inject", "Plant defects"),
          ("write", "Write files"), ("validate", "Validate")]
RUNS_DIR = Path(os.environ.get("SYNTHFORGE_RUNS_DIR") or Path(tempfile.gettempdir()) / "synthforge_runs")


class Cancelled(Exception):
    pass


class Job:
    def __init__(self, mode: str, schema: Mapping, config: Mapping, rows_total: int, request: Mapping | None = None):
        self.request = request   # what the user sent (mode, schema, scenario): a rerun starts from it
        self.id = "run-" + uuid.uuid4().hex[:10]
        self.mode, self.schema, self.config, self.rows_total = mode, schema, config, rows_total
        self.state = "running"
        self.message = ""
        self.started = time.time()
        self.finished: float | None = None
        self.cancel = threading.Event()
        self.pack = RUNS_DIR / self.id
        self.zip = RUNS_DIR / f"{self.id}.zip"
        self.done = {"import"}      # finished stages
        self.active: str | None = None
        self.progress = 0.02
        self.formats_total = max(1, len((config.get("outputs") or {}).get("formats") or []))
        self.formats_done = 0

    # -- progress callback given to run() ----------------------------------------------------------
    def note(self, msg: str) -> None:
        if self.cancel.is_set():
            raise Cancelled()
        if msg == "planning":
            self.active, self.progress = "generate", 0.1
        elif msg.startswith("writing"):
            if self.active != "write":
                self.done |= {"generate", "inject"}
                self.active = "write"
            else:
                self.formats_done += 1
            self.progress = 0.3 + 0.5 * min(1.0, self.formats_done / self.formats_total)
        elif msg == "validating":
            self.done |= {"generate", "inject", "write"}
            self.active, self.progress = "validate", 0.88

    def status(self) -> dict:
        end = self.finished or time.time()
        stages = []
        for sid, label in STAGES:
            if sid in self.done:
                st = "done"
            elif sid == self.active:
                st = "failed" if self.state == "failed" else "active" if self.state == "running" else "pending"
            else:
                st = "pending"
            stages.append({"id": sid, "label": label, "state": st})
        progress = 1.0 if self.state == "succeeded" else self.progress
        return {"runId": self.id, "state": self.state, "progress": progress, "stages": stages,
                "rowsDone": int(self.rows_total * progress) if self.state != "failed" else 0,
                "rowsTotal": self.rows_total, "elapsedMs": int((end - self.started) * 1000),
                "message": self.message or None, "simulated": False}


class Jobs:
    def __init__(self, workers: int = 2):
        self.pool = ThreadPoolExecutor(max_workers=workers, thread_name_prefix="synthforge-run")
        self.jobs: dict[str, Job] = {}

    def start(self, mode: str, schema: dict, config: dict, rows_total: int, request: Mapping | None = None) -> Job:
        job = Job(mode, schema, config, rows_total, request)
        self.jobs[job.id] = job
        RUNS_DIR.mkdir(parents=True, exist_ok=True)
        self.pool.submit(self._work, job)
        return job

    def get(self, run_id: str) -> Job | None:
        return self.jobs.get(run_id)

    def _work(self, job: Job) -> None:
        try:
            drift = load_drift_schema(job.config) if job.config.get("mode") == "pipeline" else None
            check = lambda root: validate(root, job.schema, job.config, drift_schemas=(drift,) if drift else ())
            run(job.schema, job.config, job.pack, default_stages(validate=check), make_zip=True,
                progress=job.note, drift_schema=drift)
            if job.cancel.is_set():
                raise Cancelled()
            job.done = {s for s, _ in STAGES}
            job.state = "succeeded"
        except Cancelled:
            job.state, job.message = "cancelled", "Cancelled."
        except Exception as exc:  # shown to the user, not swallowed
            job.state, job.message = "failed", f"{type(exc).__name__}: {exc}"
        finally:
            job.finished = time.time()


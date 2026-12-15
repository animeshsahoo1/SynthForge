"""Deliver a finished run to where its user would use it (journey step 9).

Pipeline mode (events in hourly batches):
  * ``folder``  copy the batches, in their ``ingest_date=/hour=`` layout, plus ``_checkpoints.jsonl`` into a new
                ``<run id>`` folder on the server machine (an existing folder is never written into).
  * ``s3``      the same tree uploaded under ``<prefix>/<run id>/`` to an S3 bucket (AWS or any S3-compatible store).
  * ``kafka``   replay the batches in time order to a topic: one message per event, the value exactly as written,
                the key the entity's primary key, headers naming the run, batch and checkpoint. After each batch its
                checkpoint record goes to a checkpoints topic. An optional delay spaces the batches out. A missing
                batch is simply never sent, duplicates are sent twice and late events arrive in a later batch, so
                the consumer meets the planted problems the way it would in production.

API mode (request cases with expected outcomes):
  * ``http``    replay every case against the user's API (base URL plus their own headers, e.g. auth) and compare the
                status it answers with the expected status. Bodies are sent exactly as generated, malformed JSON
                included. Redirects are not followed.

Every delivery runs as a background job with progress and cancel. Secrets (passwords, keys, header values) are used
for the delivery only and never stored, logged or returned.
"""

from __future__ import annotations

import csv
import json
import re
import shutil
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any, Callable, Mapping

PIPELINE_KINDS = ("folder", "s3", "kafka")
API_KINDS = ("http",)
PART = re.compile(r"ingest_date=([^/\\]+)[/\\]hour=(\d+)")


class DeliveryError(Exception):
    """A problem the user can fix (unreachable broker, missing bucket, bad URL ...)."""


class Cancelled(Exception):
    pass


# --------------------------------------------------------------------------------------------------
# background jobs
# --------------------------------------------------------------------------------------------------

class Delivery:
    def __init__(self, kind: str, run_id: str):
        self.id = "dlv-" + uuid.uuid4().hex[:10]
        self.kind, self.run_id = kind, run_id
        self.state, self.message = "running", ""
        self.done, self.total = 0, 0
        self.result: dict | None = None
        self.started, self.finished = time.time(), None
        self.cancel = threading.Event()

    def step(self, n: int = 1) -> None:
        if self.cancel.is_set():
            raise Cancelled()
        self.done += n

    def status(self) -> dict:
        end = self.finished or time.time()
        return {"deliveryId": self.id, "kind": self.kind, "runId": self.run_id, "state": self.state,
                "done": self.done, "total": self.total, "message": self.message or None,
                "elapsedMs": int((end - self.started) * 1000), "result": self.result}


class Deliveries:
    def __init__(self, workers: int = 2):
        self.pool = ThreadPoolExecutor(max_workers=workers, thread_name_prefix="synthforge-deliver")
        self.items: dict[str, Delivery] = {}

    def start(self, kind: str, run_id: str, work: Callable[[Delivery], dict]) -> Delivery:
        d = Delivery(kind, run_id)
        self.items[d.id] = d

        def go():
            try:
                d.result = work(d)
                d.state = "succeeded"
            except Cancelled:
                d.state, d.message = "cancelled", "Cancelled."
            except DeliveryError as exc:
                d.state, d.message = "failed", str(exc)
            except Exception as exc:  # shown to the user, not swallowed
                d.state, d.message = "failed", f"{type(exc).__name__}: {exc}"
            finally:
                d.finished = time.time()

        self.pool.submit(go)
        return d

    def get(self, delivery_id: str) -> Delivery | None:
        return self.items.get(delivery_id)


# --------------------------------------------------------------------------------------------------
# what a run contains
# --------------------------------------------------------------------------------------------------

def pipeline_batches(out_dir: Path) -> tuple[list[dict], dict[str, dict]]:
    """Event batches in time order, and checkpoint records keyed by the batch file they describe."""
    data = Path(out_dir) / "data"
    batches = []
    for f in sorted(data.rglob("*.jsonl")):
        rel = f.relative_to(data).as_posix()
        m = PART.search(rel)
        if not m:
            continue
        batches.append({"entity": rel.split("/")[0], "ingestDate": m.group(1), "hour": int(m.group(2)), "file": f, "rel": rel})
    if not batches:
        raise DeliveryError("This run has no event batches (this delivery is for Pipeline events runs).")
    batches.sort(key=lambda b: (b["ingestDate"], b["hour"], b["rel"]))
    checkpoints: dict[str, dict] = {}
    cp = data / "_checkpoints.jsonl"
    if cp.is_file():
        for line in cp.read_text(encoding="utf-8").splitlines():
            if line.strip():
                rec = json.loads(line)
                checkpoints[str(rec.get("file", "")).replace("\\", "/")] = rec
    return batches, checkpoints


def _pipeline_files(out_dir: Path) -> list[tuple[Path, str]]:
    batches, _ = pipeline_batches(out_dir)
    files = [(b["file"], b["rel"]) for b in batches]
    cp = Path(out_dir) / "data" / "_checkpoints.jsonl"
    if cp.is_file():
        files.append((cp, "_checkpoints.jsonl"))
    return files


def api_cases(out_dir: Path) -> list[dict]:
    """Request cases with their expected status, in file order; the batch requests come last."""
    data = Path(out_dir) / "data"
    req = data / "requests.jsonl"
    if not req.is_file():
        raise DeliveryError("This run has no API requests to replay (this delivery is for API payloads runs).")
    expected: dict[str, dict] = {}
    outcomes = data / "expected_validation_outcomes.csv"
    if outcomes.is_file():
        with outcomes.open(encoding="utf-8", newline="") as fh:
            expected = {r["case_id"]: r for r in csv.DictReader(fh)}
    responses: dict[str, int] = {}
    resp = data / "responses.jsonl"
    if resp.is_file():
        for line in resp.read_text(encoding="utf-8").splitlines():
            if line.strip():
                r = json.loads(line)
                responses[r["case_id"]] = int((r.get("response") or {}).get("status") or 0)
    cases = []
    for line in req.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        c = json.loads(line)
        e = expected.get(c["case_id"], {})
        status = int(e.get("expected_status") or responses.get(c["case_id"]) or 0)
        cases.append({"caseId": c["case_id"], "class": c.get("case_class", ""), "request": c["request"],
                      "expected": status, "expectedErrors": e.get("expected_errors", ""), "rules": e.get("config_rule_ids", "")})
    for name, cid in (("batch_request.json", "BATCH"), ("batch_request_oversize.json", "BATCH-OVERSIZE")):
        f, r = data / name, data / name.replace("request", "response")
        if f.is_file():
            status = int(json.loads(r.read_text(encoding="utf-8")).get("status") or 0) if r.is_file() else 0
            cases.append({"caseId": cid, "class": "batch", "request": json.loads(f.read_text(encoding="utf-8")),
                          "expected": status, "expectedErrors": "", "rules": ""})
    return cases


# --------------------------------------------------------------------------------------------------
# folder
# --------------------------------------------------------------------------------------------------

def _folder_root(target: Mapping[str, Any]) -> Path:
    raw = str(target.get("path") or "").strip()
    if not raw:
        raise DeliveryError("Enter the folder to deliver into, for example C:\\landing\\sensor_readings.")
    root = Path(raw).expanduser()
    if not root.is_dir():
        raise DeliveryError(f"The folder {root} does not exist on the server machine.")
    return root


def deliver_folder(d: Delivery, target: Mapping[str, Any], out_dir: Path) -> dict:
    root = _folder_root(target)
    files = _pipeline_files(out_dir)
    dest, n = root / d.run_id, 1
    while dest.exists():
        n += 1
        dest = root / f"{d.run_id}_{n}"
    d.total = len(files)
    written = 0
    for src, rel in files:
        out = dest / rel
        out.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, out)
        written += src.stat().st_size
        d.step()
    return {"kind": "folder", "location": str(dest), "files": len(files), "bytes": written}


# --------------------------------------------------------------------------------------------------
# S3
# --------------------------------------------------------------------------------------------------

def _s3(target: Mapping[str, Any]):
    try:
        import boto3
        from botocore.config import Config
    except ImportError:  # pragma: no cover - depends on the install
        raise DeliveryError("The S3 client is not installed on the server (pip install boto3).") from None
    bucket = str(target.get("bucket") or "").strip()
    if not bucket:
        raise DeliveryError("Enter the bucket name.")
    kwargs: dict[str, Any] = {"config": Config(connect_timeout=8, read_timeout=30, retries={"max_attempts": 2})}
    for key, arg in (("endpoint", "endpoint_url"), ("region", "region_name"), ("accessKey", "aws_access_key_id"),
                     ("secretKey", "aws_secret_access_key")):
        v = str(target.get(key) or "").strip()
        if v:
            kwargs[arg] = v
    return boto3.client("s3", **kwargs), bucket


def _s3_error(exc: Exception) -> str:
    msg = getattr(exc, "response", {}).get("Error", {}).get("Message") if hasattr(exc, "response") else None
    return (msg or str(exc)).splitlines()[0]


def deliver_s3(d: Delivery, target: Mapping[str, Any], out_dir: Path) -> dict:
    client, bucket = _s3(target)
    prefix = str(target.get("prefix") or "").strip().strip("/")
    base = f"{prefix}/{d.run_id}" if prefix else d.run_id
    files = _pipeline_files(out_dir)
    d.total = len(files)
    written = 0
    for src, rel in files:
        try:
            client.upload_file(str(src), bucket, f"{base}/{rel}")
        except Exception as exc:
            raise DeliveryError(f"Upload to s3://{bucket}/{base}/{rel} failed: {_s3_error(exc)}") from None
        written += src.stat().st_size
        d.step()
    return {"kind": "s3", "location": f"s3://{bucket}/{base}/", "files": len(files), "bytes": written}


# --------------------------------------------------------------------------------------------------
# Kafka
# --------------------------------------------------------------------------------------------------

def _kafka_conf(target: Mapping[str, Any]) -> dict:
    servers = str(target.get("bootstrap") or "").strip()
    if not servers:
        raise DeliveryError("Enter the bootstrap servers, for example localhost:9092.")
    conf = {"bootstrap.servers": servers, "client.id": "synthforge", "socket.timeout.ms": 8000,
            "message.timeout.ms": 30000}
    proto = str(target.get("security") or "PLAINTEXT").upper()
    conf["security.protocol"] = proto
    if proto.startswith("SASL"):
        conf["sasl.mechanisms"] = str(target.get("mechanism") or "PLAIN")
        conf["sasl.username"] = str(target.get("username") or "")
        conf["sasl.password"] = str(target.get("password") or "")
    return conf


def _topic(target: Mapping[str, Any], key: str, default: str = "") -> str:
    t = str(target.get(key) or default).strip()
    if t and not re.fullmatch(r"[A-Za-z0-9._-]{1,249}", t):
        raise DeliveryError(f"{t!r} is not a valid Kafka topic name (letters, digits, '.', '_' and '-').")
    return t


def deliver_kafka(d: Delivery, target: Mapping[str, Any], out_dir: Path, schema: Mapping[str, Any]) -> dict:
    from confluent_kafka import Producer
    topic = _topic(target, "topic")
    if not topic:
        raise DeliveryError("Enter the topic to publish to.")
    cp_topic = _topic(target, "checkpointsTopic")
    delay = max(0.0, min(float(target.get("delayMs") or 0) / 1000, 60.0))
    batches, checkpoints = pipeline_batches(out_dir)
    pk = {e["name"]: (e.get("primary_key") or [None])[0] for e in schema.get("entities", [])}
    lines = [[ln for ln in b["file"].read_text(encoding="utf-8").splitlines() if ln.strip()] for b in batches]
    d.total = sum(map(len, lines))
    producer = Producer(_kafka_conf(target))
    failures: list[str] = []

    def ack(err, _msg):
        if err is not None and len(failures) < 5:
            failures.append(str(err))

    sent, per_batch = 0, []
    for i, (b, events) in enumerate(zip(batches, lines)):
        if i and delay:
            for _ in range(int(delay * 10)):
                if d.cancel.is_set():
                    raise Cancelled()
                time.sleep(0.1)
        cp = checkpoints.get(b["rel"])
        headers = [("synthforge-run", d.run_id.encode()), ("ingest-date", b["ingestDate"].encode()),
                   ("hour", f"{b['hour']:02d}".encode())] + ([("checkpoint-id", str(cp.get("checkpoint_id", "")).encode())] if cp else [])
        key_field = pk.get(b["entity"])
        for line in events:
            key = None
            if key_field:
                try:
                    v = json.loads(line).get(key_field)
                    key = None if v is None else str(v).encode()
                except (ValueError, AttributeError):
                    key = None          # a malformed event is still sent, as written
            while True:
                try:
                    producer.produce(topic, value=line.encode("utf-8"), key=key, headers=headers, on_delivery=ack)
                    break
                except BufferError:
                    producer.poll(0.5)
            d.step()
        if producer.flush(30) > 0:
            raise DeliveryError(f"The broker did not confirm batch {b['ingestDate']} hour {b['hour']:02d} within 30 s.")
        if failures:
            raise DeliveryError(f"The broker refused messages: {failures[0]}")
        if cp and cp_topic:
            # keyed by stream: every checkpoint of a stream lands on one partition, so they stay in order
            producer.produce(cp_topic, value=json.dumps(cp).encode(), key=str(cp.get("stream") or b["entity"]).encode())
            producer.flush(30)
        sent += len(events)
        per_batch.append({"ingestDate": b["ingestDate"], "hour": b["hour"], "events": len(events)})
    hours = {(b["ingestDate"], b["hour"]) for b in batches}
    return {"kind": "kafka", "location": f"{target.get('bootstrap')} → {topic}", "topic": topic,
            "checkpointsTopic": cp_topic or None, "messages": sent, "batches": per_batch,
            "gaps": _gaps(sorted(hours))}


def _gaps(hours: list[tuple[str, int]]) -> list[str]:
    """Hours between the first and last batch of a day that have no batch (a planted missing batch)."""
    out = []
    by_day: dict[str, list[int]] = {}
    for day, h in hours:
        by_day.setdefault(day, []).append(h)
    for day, hs in by_day.items():
        out += [f"{day} hour {h:02d}" for h in range(min(hs), max(hs) + 1) if h not in hs]
    return out


# --------------------------------------------------------------------------------------------------
# HTTP replay
# --------------------------------------------------------------------------------------------------

def _base_url(target: Mapping[str, Any]) -> str:
    url = str(target.get("baseUrl") or "").strip().rstrip("/")
    if not re.match(r"^https?://[^\s/]+", url, re.I):
        raise DeliveryError("Enter the API base URL, starting with http:// or https://, for example http://localhost:8000.")
    return url


def _headers(target: Mapping[str, Any]) -> dict[str, str]:
    out = {}
    for h in target.get("headers") or []:
        name, value = str(h.get("name") or "").strip(), str(h.get("value") or "")
        if name:
            if not re.fullmatch(r"[!#$%&'*+.^_`|~0-9A-Za-z-]+", name):
                raise DeliveryError(f"{name!r} is not a valid header name.")
            out[name] = value
    return out


def _verdict(expected: int, actual: int | None) -> str:
    if actual is None:
        return "no-answer"
    if actual == expected:
        return "pass"
    if actual >= 500:
        return "server-error"
    if expected >= 400 and 200 <= actual < 300:
        return "accepted-bad"
    if 200 <= expected < 300 and actual >= 400:
        return "rejected-good"
    return "other-status"


def deliver_http(d: Delivery, target: Mapping[str, Any], out_dir: Path) -> dict:
    import httpx
    base, extra = _base_url(target), _headers(target)
    timeout = max(1.0, min(float(target.get("timeoutMs") or 10000) / 1000, 120.0))
    cases = api_cases(out_dir)
    if not target.get("includeBatch", True):
        cases = [c for c in cases if c["class"] != "batch"]
    d.total = len(cases)
    results = []
    with httpx.Client(base_url=base, timeout=timeout, follow_redirects=False, verify=bool(target.get("verifyTls", True))) as client:
        for c in cases:
            r = c["request"]
            headers = {**(r.get("headers") or {}), **extra}
            body = r.get("body")
            content = body.encode("utf-8") if isinstance(body, str) else (None if body is None else json.dumps(body).encode("utf-8"))
            t0 = time.time()
            actual, snippet, error = None, "", None
            try:
                resp = client.request(str(r.get("method", "POST")).upper(), str(r.get("path", "/")), headers=headers, content=content)
                actual, snippet = resp.status_code, resp.text[:300]
            except httpx.HTTPError as exc:
                error = f"{type(exc).__name__}: {exc}"[:200]
            results.append({"caseId": c["caseId"], "class": c["class"], "method": str(r.get("method", "POST")).upper(),
                            "path": r.get("path", "/"), "expected": c["expected"], "actual": actual,
                            "verdict": _verdict(c["expected"], actual), "ms": int((time.time() - t0) * 1000),
                            "expectedErrors": c["expectedErrors"], "rules": c["rules"], "response": snippet, "error": error})
            d.step()
    counts: dict[str, int] = {}
    for r in results:
        counts[r["verdict"]] = counts.get(r["verdict"], 0) + 1
    return {"kind": "http", "location": base, "cases": results, "counts": counts,
            "passed": counts.get("pass", 0), "total": len(results)}


# --------------------------------------------------------------------------------------------------
# connection checks
# --------------------------------------------------------------------------------------------------

def test_target(target: Mapping[str, Any]) -> dict:
    kind = target.get("kind")
    if kind == "folder":
        root = _folder_root(target)
        return {"ok": True, "message": f"Folder found. A new subfolder named after the run will be created in {root}."}
    if kind == "s3":
        client, bucket = _s3(target)
        try:
            client.head_bucket(Bucket=bucket)
        except Exception as exc:
            raise DeliveryError(f"Cannot use bucket {bucket!r}: {_s3_error(exc)}") from None
        return {"ok": True, "message": f"Bucket {bucket} is reachable."}
    if kind == "kafka":
        from confluent_kafka.admin import AdminClient
        topic = _topic(target, "topic")
        try:
            meta = AdminClient(_kafka_conf(target)).list_topics(timeout=8)
        except Exception as exc:
            raise DeliveryError(f"Cannot reach the Kafka cluster: {str(exc).splitlines()[0]}") from None
        exists = bool(topic) and topic in meta.topics
        return {"ok": True, "message": f"Connected to {len(meta.brokers)} broker(s). "
                + (f"Topic {topic} exists." if exists else f"Topic {topic or '(none entered)'} does not exist yet; it is created on first publish only if the cluster allows auto-creation.")}
    if kind == "http":
        import httpx
        base, extra = _base_url(target), _headers(target)
        try:
            with httpx.Client(timeout=8, follow_redirects=False) as client:
                status = client.get(base + "/", headers=extra).status_code
        except httpx.HTTPError as exc:
            raise DeliveryError(f"Cannot reach {base}: {type(exc).__name__}: {exc}"[:240]) from None
        return {"ok": True, "message": f"{base} answered (HTTP {status} on GET /)."}
    raise DeliveryError("Unknown delivery target.")


def start(deliveries: Deliveries, target: Mapping[str, Any], mode: str, run_id: str, out_dir: Path, schema: Mapping[str, Any]) -> Delivery:
    kind = target.get("kind")
    allowed = PIPELINE_KINDS if mode == "pipeline" else API_KINDS if mode == "api" else ()
    if kind not in allowed:
        raise DeliveryError(f"{kind!r} delivery is not available for {mode} runs.")
    target = dict(target)
    work = {"folder": lambda d: deliver_folder(d, target, out_dir),
            "s3": lambda d: deliver_s3(d, target, out_dir),
            "kafka": lambda d: deliver_kafka(d, target, out_dir, schema),
            "http": lambda d: deliver_http(d, target, out_dir)}[kind]
    # check what the run holds before starting, so a wrong mode fails at once
    (pipeline_batches if mode == "pipeline" else api_cases)(out_dir)
    return deliveries.start(kind, run_id, work)

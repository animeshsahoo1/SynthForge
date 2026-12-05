"""API mode: single requests, one batch call and response-contract cases. Each body is treated as one row.

Case ids: API-001.., BATCH-01#<index>, RSP-001... Each body carries only its schema fields plus the internal tag _case_id. Clean bodies come from the generator; the request entity needs
layout(config)[request] bodies (singles first, then batch items), the response entity layout(config)[response].
"""
import copy
from dataclasses import dataclass, field

from .. import engine
from ..adapters.rng import stream
from ..defects import get
from ..ledger import LedgerEntry
from ..planner.allocate import Shortfall

SPECIAL = ("IDEMPOTENCY_REPLAY", "BATCH_SIZE_VIOLATION")  # add whole cases or batches, so the engine does not see them
DEFAULT_MAX_BATCH = 20


@dataclass
class ApiResult:
    cases: list  # {case_id, endpoint, case_class, expected_status, expected_errors, config_rule_ids, entity, body}
    ledger: list
    shortfalls: list
    batches: list = field(default_factory=list)  # oversize batches: {case_id, endpoint, items, expected_status, ...}


def _groups(config) -> dict:
    """Which defect rules belong to singles, batch items and response cases."""
    batch = set(config.raw["api"].get("batch", {}).get("invalid_items_from", []))
    response = set(config.raw["api"].get("response_contract_cases", {}).get("invalid_from", []))
    usual = [d for d in config.defects if d.defect_id not in SPECIAL]
    return {"single": [d for d in usual if d.id not in batch | response],
            "batch": [d for d in usual if d.id in batch],
            "response": [d for d in usual if d.id in response],
            "special": [d for d in config.defects if d.defect_id in SPECIAL]}


def _sizes(config) -> dict:
    api = config.raw["api"]
    groups = _groups(config)
    invalid = {name: sum(d.count or 1 for d in rules) for name, rules in groups.items() if name != "special"}
    return {"single": api.get("valid_cases", 0) + invalid["single"],
            "batch": api.get("batch", {}).get("valid_items", 0) + invalid["batch"],
            "response": api.get("response_contract_cases", {}).get("valid", 0) + invalid["response"]}


def entities(schema, config) -> tuple:
    """(request entity, response entity) from the rules' targets, defaulting to schema order."""
    groups = _groups(config)
    request = next((d.target["entity"] for d in groups["single"]), schema.entities[0].name)
    response = next((d.target["entity"] for d in groups["response"]), schema.entities[-1].name)
    return request, response


def layout(schema, config) -> dict:
    sizes = _sizes(config)
    request, response = entities(schema, config)
    return {request: sizes["single"] + sizes["batch"], response: sizes["response"]}


def run(schema, config, catalog: dict, rows: dict, profile: dict, pack_id: str | None = None) -> ApiResult:
    if config.mode != "api" or "api" not in config.raw:
        raise ValueError("API provider needs a config with mode 'api' and an 'api' section")
    request, response = entities(schema, config)
    for name, needed in layout(schema, config).items():
        if len(rows.get(name, [])) < needed:
            raise ValueError(f"API mode needs {needed} clean {name} bodies, got {len(rows.get(name, []))}")
    sizes, groups = _sizes(config), _groups(config)
    endpoint = config.raw["api"].get("endpoint", "")
    batch_endpoint = config.raw["api"].get("batch", {}).get("endpoint", endpoint)
    parts = (
        ("single", request, rows[request][: sizes["single"]], endpoint, lambda i: f"API-{i + 1:03d}"),
        ("batch", request, rows[request][sizes["single"]: sizes["single"] + sizes["batch"]], batch_endpoint,
         lambda i: f"BATCH-01#{i}"),
        ("response", response, rows[response][: sizes["response"]], f"response contract: "
         f"{''.join(w.title() for w in response.split('_'))}", lambda i: f"RSP-{i + 1:03d}"),
    )
    cases, ledger, shortfalls = [], [], []
    for group, entity, bodies, where, case_id in parts:
        if not bodies:
            continue
        part = copy.copy(config)
        part.defects, part.boundary_cases = groups[group], []
        part.formats = ["json"]  # bodies are JSON, whatever the outcome sheet is written as
        part.seed = f"{config.seed}:{group}"
        part.quality_mix = {}
        part_rows = {entity: bodies}
        if part.defects:
            plan = engine.make_plan(schema, part, catalog, part_rows, {})
            result = engine.inject(schema, part, catalog, part_rows, plan, pack_id=pack_id or config.config_id)
            shortfalls += [Shortfall(**s) for s in result.report["shortfalls"]]
            out, entries = result.rows[entity], result.ledger
        else:
            out, entries = copy.deepcopy(bodies), []
        if len(out) != len(bodies):
            raise ValueError("API mode supports value and rule defects; a defect added or removed a body")
        by_row = {}
        for entry in entries:
            by_row.setdefault(id(entry.row), []).append(entry)
        for i, body in enumerate(out):
            envelope = body.get("_envelope") or {}
            for tag in [k for k in body if k.startswith("_")]:  # the generator's row tags mean nothing for a request
                del body[tag]
            body["_case_id"] = case_id(i)  # internal tag (build plan); writers never write _ keys
            mine = by_row.get(id(body), [])
            for entry in mine:
                entry.record_ref = entry.record_position = case_id(i)
                ledger.append(entry)
            bad = [e for e in mine if e.expected_check != "none" and e.case_class == "bad"]
            if group == "response":
                status = "violates" if bad else "conforms"
            else:
                status = (getattr(get(bad[0].defect_id), "status", 422) if bad else 201)
            cases.append({"case_id": case_id(i), "endpoint": where, "case_class": "invalid" if bad else "valid",
                          "expected_status": status,
                          "expected_errors": ";".join(_error(e) for e in bad),
                          "config_rule_ids": ";".join(e.config_rule_id for e in mine), "entity": entity,
                          "body": body, "envelope": envelope})
    batches = []
    if groups["special"]:
        _special(groups["special"], config, request, cases, ledger, shortfalls, batches, batch_endpoint)
    for number, entry in enumerate(ledger, 1):
        entry.ledger_id = f"L{number:04d}"
    return ApiResult(cases, ledger, shortfalls, batches)


def _special(rules, config, request, cases, ledger, shortfalls, batches, batch_endpoint) -> None:
    """Replays of a valid request, and batches over the size limit. They add cases, so they run after the engine."""
    valid = [c for c in cases if c["case_id"].startswith("API-") and c["case_class"] == "valid"]
    singles = [c for c in cases if c["case_id"].startswith("API-")]
    for rule in rules:
        wanted = rule.count if rule.count is not None else 1
        if rule.defect_id == "IDEMPOTENCY_REPLAY":
            order = list(range(len(valid)))
            stream(config.seed, "defects", "replay", rule.id).shuffle(order)
            made = 0
            for index in order[:wanted]:
                original = valid[index]
                new_id = f"API-{len(singles) + 1:03d}"
                key_name = rule.params.get("header", "Idempotency-Key")
                replay = {**copy.deepcopy(original), "case_id": new_id, "case_class": "invalid", "expected_status": 409,
                          "expected_errors": f"headers.{key_name}:idempotency_replay", "config_rule_ids": rule.id,
                          "envelope": {"replay_of": original["case_id"]}}
                replay["body"]["_case_id"] = new_id
                position = max(i for i, c in enumerate(cases) if c["case_id"].startswith("API-")) + 1
                cases.insert(position, replay)
                singles.append(replay)
                ledger.append(LedgerEntry(rule.id, "bad", "IDEMPOTENCY_REPLAY", request, "idempotency_replay",
                                          record_ref=new_id, record_position=new_id, field=f"headers.{key_name}",
                                          original_value="", injected_value=f"same key as {original['case_id']}",
                                          notes=f"same request and key as {original['case_id']}; expected 409"))
                made += 1
            if made < wanted:
                shortfalls.append(Shortfall(rule.id, rule.defect_id, wanted, made, "not enough valid requests to replay"))
        else:  # BATCH_SIZE_VIOLATION
            limit = int((config.raw["api"].get("batch") or {}).get("max_items", DEFAULT_MAX_BATCH))
            pool = [c["body"] for c in cases if c["case_class"] == "valid" and c["case_id"].startswith(("API-", "BATCH-"))]
            if not pool:
                shortfalls.append(Shortfall(rule.id, rule.defect_id, wanted, 0, "no valid request to fill a batch"))
                continue
            for n in range(wanted):
                case_id = f"BATCH-{len(batches) + 2:02d}"
                items = [copy.deepcopy(pool[i % len(pool)]) for i in range(limit + 1)]
                batches.append({"case_id": case_id, "endpoint": batch_endpoint, "case_class": "invalid", "expected_status": 413,
                                "expected_errors": "items:batch_size", "config_rule_ids": rule.id, "entity": request,
                                "items": items, "limit": limit})
                ledger.append(LedgerEntry(rule.id, "bad", "BATCH_SIZE_VIOLATION", request, "batch_size",
                                          record_ref=case_id, record_position=case_id, field="items",
                                          original_value=f"at most {limit}", injected_value=str(limit + 1),
                                          notes=f"batch of {limit + 1} items; expected 413"))


def _error(entry) -> str:
    return f"{entry.field}:{entry.expected_check}"


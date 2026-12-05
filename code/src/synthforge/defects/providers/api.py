"""API mode: single requests, one batch call and response-contract cases. Each body is treated as one row.

Boundary cases (a value exactly on a limit) go on single requests, which stay valid (201).
Single requests follow the quality mix and the profile as dataset rows do: a counted rule adds that many invalid requests
to the valid ones; a weighted or percentage rule, or a profile with no defect rules, turns some valid requests invalid,
within the bad percentage. In the batch and the response cases every named rule is counted (one row if no count).

Case ids: API-001.., BATCH-01#<index>, RSP-001... Each body carries only its schema fields plus the internal tag _case_id. Clean bodies come from the generator; the request entity needs
layout(config)[request] bodies (singles first, then batch items), the response entity layout(config)[response].
"""
import copy
from collections import Counter
from dataclasses import dataclass, field

from .. import engine
from ..adapters.rng import stream
from ..defects import get
from ..ledger import LedgerEntry
from ..planner.allocate import BATCH_DEFECTS, Shortfall
from ..planner.eligibility import ROW_COUNT

SPECIAL = ("IDEMPOTENCY_REPLAY", "BATCH_SIZE_VIOLATION")  # add whole cases or batches, so the engine does not see them
DEFAULT_MAX_BATCH = 20
PIPELINE_ONLY = BATCH_DEFECTS | {"LATE_OR_OUT_OF_ORDER_EVENT"}
ENVELOPE = {"MALFORMED_JSON", "WRONG_CONTENT_TYPE", "MISSING_REQUIRED_HEADER"}  # around the body: one per HTTP request


@dataclass
class ApiResult:
    cases: list  # {case_id, endpoint, case_class, expected_status, expected_errors, config_rule_ids, entity, body}
    ledger: list
    shortfalls: list
    batches: list = field(default_factory=list)  # oversize batches: {case_id, endpoint, items, expected_status, ...}
    applied_rules: list = field(default_factory=list)  # every rule planned, profile ones included (for the manifest)


def _groups(config) -> dict:
    """Which defect rules belong to singles, batch items and response cases. A response-contract break is always a
    response case (as the UI counts it), even when `invalid_from` does not name it."""
    batch = set(config.raw["api"].get("batch", {}).get("invalid_items_from", []))
    response = set(config.raw["api"].get("response_contract_cases", {}).get("invalid_from", []))
    response |= {d.id for d in config.defects if d.defect_id == "RESPONSE_CONTRACT_BREAK" and d.id not in batch}
    usual = [d for d in config.defects if d.defect_id not in SPECIAL]
    return {"single": [d for d in usual if d.id not in batch | response],
            "batch": [d for d in usual if d.id in batch],
            "response": [d for d in usual if d.id in response],
            "special": [d for d in config.defects if d.defect_id in SPECIAL]}


def counted(rule) -> int | None:
    """Rows a rule asks for by number (count or record positions), or None if it shares a budget."""
    if rule.count is not None:
        return rule.count
    if rule.record_positions:
        return len(rule.record_positions)
    return None


def _as_counted(rules) -> list:
    """Batch items and response cases are listed one by one: a rule with no count stands for one."""
    out = []
    for rule in rules:
        if counted(rule) is None:
            rule = copy.copy(rule)
            rule.count, rule.percentage, rule.weight = 1, None, None
        out.append(rule)
    return out


def _sizes(schema, config) -> dict:
    api = config.raw["api"]
    groups = _groups(config)
    request = entities(schema, config)[0]
    # Each boundary case is one more request, listed like a counted defect (it stays valid, expected 201).
    edges = sum(b.target.get("entity", request) == request for b in config.boundary_cases)
    invalid = {"single": sum(counted(d) or 0 for d in groups["single"]) + edges,
               "batch": sum(counted(d) for d in _as_counted(groups["batch"])),
               "response": sum(counted(d) for d in _as_counted(groups["response"]))}
    return {"single": api.get("valid_cases", 0) + invalid["single"],
            "batch": api.get("batch", {}).get("valid_items", 0) + invalid["batch"],
            "response": api.get("response_contract_cases", {}).get("valid", 0) + invalid["response"]}


def entities(schema, config) -> tuple:
    """(request entity, response entity) from the rules' targets, defaulting to schema order."""
    groups = _groups(config)
    request = next((d.target["entity"] for d in groups["single"] if "entity" in d.target), schema.entities[0].name)
    response = next((d.target["entity"] for d in groups["response"] if "entity" in d.target), schema.entities[-1].name)
    return request, response


def layout(schema, config) -> dict:
    config = refused(config)[0]
    sizes = _sizes(schema, config)
    request, response = entities(schema, config)
    return {request: sizes["single"] + sizes["batch"], response: sizes["response"]}


def refused(config, catalog: dict | None = None) -> tuple:
    """(config without the rules API mode cannot apply, a shortfall for each, with the reason).
    With no catalog, unknown defect ids are kept (the engine reports them)."""
    api = config.raw["api"]
    named = {d.id for d in config.defects}
    batch_items = set((api.get("batch") or {}).get("invalid_items_from", []))
    responses = set((api.get("response_contract_cases") or {}).get("invalid_from", []))
    out, kept = [], []
    for rule in config.defects:
        if catalog is not None and rule.defect_id not in catalog:
            reason = f"{rule.defect_id!r} is not a defect in the catalog"
        elif rule.defect_id in PIPELINE_ONLY:
            reason = f"{rule.defect_id} needs pipeline mode (batches of events)"
        elif rule.defect_id in ROW_COUNT:
            reason = f"{rule.defect_id} is not available in API mode: each request is one body "                      "(use IDEMPOTENCY_REPLAY to send one twice)"
        elif rule.defect_id in ENVELOPE and rule.id in batch_items:
            reason = f"{rule.defect_id} changes the whole HTTP request, not one item of a batch; "                      "use it on a single request (a whole-batch call needs the runner and validator)"
        elif rule.defect_id in ENVELOPE and rule.id in responses:
            reason = f"{rule.defect_id} is about the request; response cases check the body only"
        else:
            kept.append(rule)
            continue
        out.append(Shortfall(rule.id, rule.defect_id, counted(rule) or 0, 0, reason))
    for section, key in (("batch", "invalid_items_from"), ("response_contract_cases", "invalid_from")):
        for missing in [i for i in (api.get(section) or {}).get(key, []) if i not in named]:
            out.append(Shortfall(missing, "", 1, 0, f"api.{section}.{key} names {missing}, which is not a defect rule"))
    config = copy.copy(config)
    config.defects = kept
    return config, out


def run(schema, config, catalog: dict, rows: dict, profile: dict, pack_id: str | None = None) -> ApiResult:
    if config.mode != "api" or "api" not in config.raw:
        raise ValueError("API provider needs a config with mode 'api' and an 'api' section")
    named = bool(config.defects or config.boundary_cases)  # before refusals: a refused rule still means "not the profile"
    config, refusals = refused(config, catalog)
    request, response = entities(schema, config)
    for name, needed in layout(schema, config).items():
        if len(rows.get(name, [])) < needed:
            raise ValueError(f"API mode needs {needed} clean {name} bodies, got {len(rows.get(name, []))}")
    sizes, groups = _sizes(schema, config), _groups(config)
    endpoint = config.raw["api"].get("endpoint", "")
    batch_endpoint = config.raw["api"].get("batch", {}).get("endpoint", endpoint)
    parts = (
        ("single", request, rows[request][: sizes["single"]], endpoint, lambda i: f"API-{i + 1:03d}"),
        ("batch", request, rows[request][sizes["single"]: sizes["single"] + sizes["batch"]], batch_endpoint,
         lambda i: f"BATCH-01#{i}"),
        ("response", response, rows[response][: sizes["response"]], f"response contract: "
         f"{''.join(w.title() for w in response.split('_'))}", lambda i: f"RSP-{i + 1:03d}"),
    )
    cases, ledger, shortfalls, applied = [], [], list(refusals), []
    for b in config.boundary_cases:
        if b.target.get("entity", request) != request:
            shortfalls.append(Shortfall(b.id, "BOUNDARY_VALUE", 1, 0,
                                        f"boundary cases apply to the request entity ({request}) only"))
    for group, entity, bodies, where, case_id in parts:
        if not bodies:
            continue
        part = copy.copy(config)
        part.formats = ["json"]  # bodies are JSON, whatever the outcome sheet is written as
        part.seed = f"{config.seed}:{group}"
        part_rows = {entity: bodies}
        if group == "single":
            # Like dataset rows: the quality mix and the profile apply. As in dataset mode, the profile picks the
            # defects only when the config names none at all (a config naming only a replay or a response rule
            # leaves the single requests clean).
            part.defects, part_profile = groups[group], profile
            # A boundary case is a valid request with a value exactly on a limit: expected 201, listed in the ledger.
            part.boundary_cases = [b for b in config.boundary_cases if b.target.get("entity", request) == request]
            planned = bool(part.defects or part.boundary_cases) or (
                not named and bool(profile.get("suggested_defects")))
        else:
            part.defects, part.boundary_cases, part_profile = _as_counted(groups[group]), [], {}
            part.quality_mix = {}
            planned = bool(part.defects)
        if planned:
            plan = engine.make_plan(schema, part, catalog, part_rows, part_profile)
            result = engine.inject(schema, part, catalog, part_rows, plan, pack_id=pack_id or config.config_id)
            applied += [{**r, "group": group} for r in result.report["applied_rules"]]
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
    made = Counter(e.config_rule_id for e in ledger)
    applied += [{"id": r.id, "defect_id": r.defect_id, "entity": request, "class": "bad",
                 "requested_rows": r.count if r.count is not None else 1, "actual_rows": made[r.id], "how": "count",
                 "group": "special"} for r in groups["special"]]
    return ApiResult(cases, ledger, shortfalls, batches, applied)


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


"""API mode: single requests, one batch call and response-contract cases. Each body is treated as one row.

Case ids: API-001.., BATCH-01#<index>, RSP-001... Each body carries only its schema fields plus the internal tag _case_id. Clean bodies come from the generator; the request entity needs
layout(config)[request] bodies (singles first, then batch items), the response entity layout(config)[response].
"""
import copy
from dataclasses import dataclass

from .. import engine
from ..planner.allocate import Shortfall


@dataclass
class ApiResult:
    cases: list  # {case_id, endpoint, case_class, expected_status, expected_errors, config_rule_ids, entity, body}
    ledger: list
    shortfalls: list


def _groups(config) -> dict:
    """Which defect rules belong to singles, batch items and response cases."""
    batch = set(config.raw["api"].get("batch", {}).get("invalid_items_from", []))
    response = set(config.raw["api"].get("response_contract_cases", {}).get("invalid_from", []))
    return {"single": [d for d in config.defects if d.id not in batch | response],
            "batch": [d for d in config.defects if d.id in batch],
            "response": [d for d in config.defects if d.id in response]}


def _sizes(config) -> dict:
    api = config.raw["api"]
    groups = _groups(config)
    invalid = {name: sum(d.count or 1 for d in rules) for name, rules in groups.items()}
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
                status = 422 if bad else 201
            cases.append({"case_id": case_id(i), "endpoint": where, "case_class": "invalid" if bad else "valid",
                          "expected_status": status,
                          "expected_errors": ";".join(_error(e) for e in bad),
                          "config_rule_ids": ";".join(e.config_rule_id for e in mine), "entity": entity,
                          "body": body})
    for number, entry in enumerate(ledger, 1):
        entry.ledger_id = f"L{number:04d}"
    return ApiResult(cases, ledger, shortfalls)


def _error(entry) -> str:
    return f"{entry.field}:{entry.expected_check}"


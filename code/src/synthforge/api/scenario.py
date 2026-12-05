"""Convert between the UI's ``Scenario`` (camelCase) and a generation config.

``scenario_from_config`` shows a base config in the UI. ``build_config`` lays the user's scenario on the mode's base
config: what the UI edits is replaced, everything else (distributions, pipeline and api sections, boundary
parameters, rule parameters) is kept.
"""

from __future__ import annotations

import copy
import json
import re
from functools import lru_cache
from pathlib import Path
from typing import Any, Mapping

from synthforge.generate import resolve_volumes
from synthforge.model import Config, Schema

DATA = Path(__file__).resolve().parents[1] / "defects" / "data"
BOUNDARY = "BOUNDARY_VALUE"
NOT_BUILT = {"parquet"}   # skipped on purpose (BUILD_PLAN, 6 Dec): never shown, never requested
MIX = (("bad_pct", "badPct"), ("anomaly_pct", "anomalyPct"), ("boundary_valid_pct", "boundaryPct"))


@lru_cache(maxsize=1)
def catalog() -> dict:
    return json.loads((DATA / "defect_catalog.json").read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def profiles() -> list[dict]:
    return [json.loads(p.read_text(encoding="utf-8")) for p in sorted((DATA / "profiles").glob("*.json"))]


def pct(value: Any) -> float:
    """'5', '5%', 5 -> 5.0; anything else 0."""
    if isinstance(value, bool):
        return 0.0
    if isinstance(value, (int, float)):
        return float(value)
    m = re.fullmatch(r"\s*(\d+(?:\.\d+)?)\s*%?\s*", str(value or ""))
    return float(m.group(1)) if m else 0.0


def _num(value: float) -> int | float:
    return int(value) if float(value).is_integer() else value


def _seed(text: str) -> int | str:
    text = str(text).strip()
    return int(text) if re.fullmatch(r"\d+", text) else text


# ---- stream and api volume ------------------------------------------------------------------------

def main_entity(schema: Mapping, config: Mapping) -> str:
    """The entity the volume number of a pipeline or API config counts."""
    entities = schema["entities"]
    if config.get("mode") == "pipeline":
        return next((e["name"] for e in entities if e.get("stream")), entities[0]["name"])
    return entities[0]["name"]


def _api_edges(schema: Mapping, config: Mapping) -> int:
    """Boundary cases on the request entity: each is one more request, valid, expected 201."""
    request = schema["entities"][0]["name"]
    return sum((b.get("target") or {}).get("entity", request) == request for b in config.get("boundary_cases", []))


def api_counts(schema: Mapping, config: Mapping) -> tuple[dict[str, int], dict[str, int]]:
    """API mode: (valid cases, invalid cases) per entity. The UI shows their sum as the number of rows.

    A rule with a count (or record positions) adds that many invalid requests; a weighted or percentage rule turns
    valid requests invalid and adds none. In a batch or a response case a rule with no count stands for one row.
    """
    api = config.get("api") or {}
    request, response = schema["entities"][0]["name"], schema["entities"][-1]["name"]
    answered = set((api.get("response_contract_cases") or {}).get("invalid_from", []))
    batch = set((api.get("batch") or {}).get("invalid_items_from", []))
    invalid = {request: 0, response: 0}
    for d in config.get("defects", []):
        if d["defect_id"] == "BATCH_SIZE_VIOLATION":   # an oversize batch call, not rows
            continue
        named = d.get("count") if d.get("count") is not None else len(d.get("record_positions") or []) or None
        if d["id"] in answered or d["defect_id"] == "RESPONSE_CONTRACT_BREAK":
            invalid[response] += named or 1
        else:
            invalid[request] += named or (1 if d["id"] in batch else 0)
    valid = {request: int(api.get("valid_cases", 0)) + int((api.get("batch") or {}).get("valid_items", 0)) + _api_edges(schema, config),
             response: int((api.get("response_contract_cases") or {}).get("valid", 0))}
    if request == response:  # one entity plays both parts
        valid, invalid = {request: sum(valid.values())}, {request: invalid[request]}
    return valid, invalid


def volumes(schema: Mapping, config: Mapping) -> dict[str, int]:
    mode = config.get("mode", "dataset")
    if mode == "pipeline":
        p = config.get("pipeline") or {}
        return {main_entity(schema, config): int(p.get("batches", 0)) * int(p.get("events_per_batch", 0))}
    if mode == "api":
        valid, invalid = api_counts(schema, config)
        return {e: valid[e] + invalid[e] for e in valid}
    return resolve_volumes(Schema.model_validate(schema), Config.model_validate(config))


# ---- config -> scenario ---------------------------------------------------------------------------

def scenario_from_config(config: Mapping, schema: Mapping) -> dict:
    profile = next((p for p in profiles() if p.get("profile_id") == config.get("profile")), {})
    base_mix = profile.get("quality_mix") or {}
    dataset = ((config.get("quality_mix") or {}).get("dataset")) or {}
    scenario: dict[str, Any] = {
        "profileId": config.get("profile") or "valid", "seed": str(config.get("seed", 1)),
        "volume": volumes(schema, config)}
    for key, camel in MIX:
        scenario[camel] = pct(dataset.get(key, base_mix.get(key)))
    entity_mix = {}
    for entity, mix in ((config.get("quality_mix") or {}).get("entities") or {}).items():
        entity_mix[entity] = {camel: pct(mix[key]) for key, camel in MIX if key in mix}
    scenario["entityMix"] = entity_mix
    main = main_entity(schema, config)
    rules = []
    for d in config.get("defects", []):
        target = d.get("target") or {}
        rule: dict[str, Any] = {"id": d["id"], "defectId": d["defect_id"], "entity": target.get("entity") or main}
        if target.get("field"):
            rule["field"] = target["field"]
        if isinstance(target.get("batch"), int):
            rule["batch"] = target["batch"]
        if d.get("count") is not None:
            rule["count"] = d["count"]
        if d.get("percentage") is not None:
            rule["pct"] = pct(d["percentage"])
        rules.append(rule)
    for b in config.get("boundary_cases", []):
        target = b.get("target") or {}
        rule = {"id": b["id"], "defectId": BOUNDARY, "entity": target.get("entity") or main}
        if target.get("field"):
            rule["field"] = target["field"]
        rules.append(rule)
    scenario["defects"] = rules
    scenario["distributions"] = [{"key": key, **{k: v for k, v in dist.items() if v is not None}}
                                 for key, dist in (config.get("distributions") or {}).items()]
    for key, camel in WEB_FORM_SETTINGS:
        if config.get(key) in WEB_FORM_CHOICES:
            scenario[camel] = config[key]
    scenario["formats"] = [f for f in ((config.get("outputs") or {}).get("formats") or ["csv", "json"]) if f not in NOT_BUILT]
    dr = config.get("date_range") or {}
    scenario["dateFrom"] = str(dr.get("start") or "2026-01-01")[:10]
    scenario["dateTo"] = str(dr.get("end") or "2026-12-31")[:10]
    return scenario


# ---- scenario -> config ---------------------------------------------------------------------------

BATCH_DEFECTS = ("VOLUME_SPIKE", "TIMESTAMP_GAP", "DISTRIBUTION_SHIFT", "MISSING_BATCH")   # pipeline rules that name a batch
WEB_FORM_SETTINGS = (("boundary_pairs", "boundaryPairs"), ("bad_inputs", "badInputs"))
WEB_FORM_CHOICES = ("off", "within_budget", "all")


def _boundary_side(schema: Mapping, target: Mapping) -> str | None:
    """Which limit of the field a boundary row sits on, when the UI did not say: the upper one, else the lower one."""
    entity = next((e for e in schema.get("entities", []) if e["name"] == target.get("entity")), None)
    field = next((f for f in (entity or {}).get("fields", []) if f["name"] == target.get("field")), None)
    if not field:
        return None
    for side in ("max", "min", "max_length", "min_length", "max_items", "min_items"):
        if field.get(side) is not None and (side.endswith(("length", "items")) or field.get("type") in
                                            ("integer", "decimal", "date", "timestamp")):
            return side
    return None


def build_config(base: Mapping, schema: Mapping, scenario: Mapping) -> dict:
    cfg = copy.deepcopy(dict(base))
    cfg["seed"] = _seed(scenario.get("seed", cfg.get("seed", 1)))
    cfg["profile"] = scenario.get("profileId") or cfg.get("profile")
    cfg.pop("profile_file", None)
    mode = cfg.get("mode", "dataset")

    # volume: only entities the user changed are replaced; the others keep their relationship-based sizes
    wanted = scenario.get("volume") or {}
    if mode == "dataset" and not cfg.get("volume"):   # a schema that is not one of our samples: sizes come from the scenario
        cfg["volume"] = {e["name"]: int(wanted.get(e["name"], 100)) for e in schema["entities"]}
    have = volumes(schema, cfg)
    changed = {e: int(n) for e, n in wanted.items() if e in have and int(n) != have[e]}
    if mode == "pipeline" and changed:
        p = cfg.setdefault("pipeline", {})
        batches = max(1, int(p.get("batches", 1)))
        p["events_per_batch"] = max(1, round(next(iter(changed.values())) / batches))
    elif mode == "api" and changed:
        pass  # applied after the defect rules are known: the UI's rows are valid plus invalid cases
    elif changed:
        vol = dict(cfg.get("volume") or {})
        vol.update(changed)
        cfg["volume"] = vol

    # quality mix
    mix: dict[str, Any] = {k: v for k, v in (cfg.get("quality_mix") or {}).items() if k not in ("dataset", "entities")}
    mix["dataset"] = {key: _num(scenario.get(camel, 0) or 0) for key, camel in MIX}
    mix["entities"] = {e: {key: _num(m[camel]) for key, camel in MIX if m.get(camel) is not None}
                       for e, m in (scenario.get("entityMix") or {}).items()}
    cfg["quality_mix"] = mix

    # defect and boundary rules: what the user chose, with the base rule's other settings kept by id
    old_defects = {d["id"]: d for d in base.get("defects", [])}
    old_boundary = {b["id"]: b for b in base.get("boundary_cases", [])}
    defects, boundary = [], []
    for rule in scenario.get("defects") or []:
        target = {"entity": rule["entity"]}
        if rule.get("field"):
            target["field"] = rule["field"]
        if rule["defectId"] == BOUNDARY:
            old = old_boundary.get(rule["id"], {})
            case = {**old, "id": rule["id"], "target": {**(old.get("target") or {}), **target}}
            side = None if (old.get("params") or {}).get("side") else _boundary_side(schema, case["target"])
            if side:   # without a side the engine cannot place the row
                case["params"] = {**(old.get("params") or {}), "side": side}
            boundary.append(case)
            continue
        old = old_defects.get(rule["id"], {})
        kept = {k: v for k, v in (old.get("target") or {}).items() if k != "batch"}   # the batch is the user's to set
        if rule.get("batch") is not None and rule["defectId"] in BATCH_DEFECTS:
            target["batch"] = int(rule["batch"])
        new = {**{k: v for k, v in old.items() if k not in ("count", "percentage", "weight", "record_positions")},
               "id": rule["id"], "defect_id": rule["defectId"], "target": {**kept, **target}}
        if rule.get("count") is not None:
            new["count"] = int(rule["count"])
        elif rule.get("pct") is not None:
            new["percentage"] = _num(rule["pct"])
        elif old.get("record_positions"):
            new["record_positions"] = old["record_positions"]
        else:
            new["weight"] = old.get("weight", 1)
        defects.append(new)
    cfg["defects"] = defects
    cfg["boundary_cases"] = boundary

    if mode == "api" and changed:
        _, invalid = api_counts(schema, cfg)
        api = cfg.setdefault("api", {})
        request, response = schema["entities"][0]["name"], schema["entities"][-1]["name"]
        batch_valid = int((api.get("batch") or {}).get("valid_items", 0))
        if request in changed:
            api["valid_cases"] = changed[request] - invalid[request] - batch_valid - _api_edges(schema, cfg)
        if response in changed and response != request:
            api.setdefault("response_contract_cases", {})["valid"] = changed[response] - invalid[response]

    if "distributions" in scenario:   # the user's list replaces the base config's (the UI shows all of them)
        cfg["distributions"] = {d["key"]: {k: v for k, v in d.items() if k != "key"}
                                for d in scenario["distributions"] if d.get("key") and d.get("type")}

    for key, camel in WEB_FORM_SETTINGS:   # web form tests: "auto" (or nothing) leaves the choice to the profile
        if scenario.get(camel) in WEB_FORM_CHOICES:
            cfg[key] = scenario[camel]
        elif scenario.get(camel) == "auto":
            cfg.pop(key, None)

    outputs = dict(cfg.get("outputs") or {})
    outputs["formats"] = [f for f in (scenario.get("formats") or outputs.get("formats") or ["csv", "json"]) if f not in NOT_BUILT] or ["csv", "json"]
    cfg["outputs"] = outputs

    if cfg.get("date_range") and scenario.get("dateFrom") and scenario.get("dateTo"):
        cfg["date_range"] = {**cfg["date_range"], "start": scenario["dateFrom"], "end": scenario["dateTo"]}
    return cfg

"""Pre-flight: check a schema and config before generating, and say why something will not work.

    python -m synthforge.planner.preflight path/to/config.json [--schema path/to/schema.json]

Returns ``{"ok": bool, "problems": [...], "warnings": [...], "counts": [...]}``:

* problems  stop the run: the privacy gate, schema and config errors, rule definitions, defect rules
            that name a missing entity, field, rule or relationship, an unknown defect id, batch defects
            outside pipeline mode, quality-mix shares over 100%;
* warnings  the run goes ahead but gives less than asked: shortfalls with the engine's own reason (found
            by planning on the real clean rows), formats that will be skipped, a defect whose target type
            does not fit;
* counts    the planned rows per defect rule with the maths (``defects.explain``).

Nothing is written to disk.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Mapping

from pydantic import ValidationError

from synthforge import privacy, rules
from synthforge.generate import ConfigError, generate
from synthforge.model import Config, Schema
from synthforge.writers import ENTITY_WRITERS, SCHEMA_WRITERS, normalize_format

BATCH = {"MISSING_BATCH", "VOLUME_SPIKE", "TIMESTAMP_GAP", "DISTRIBUTION_SHIFT", "SCHEMA_DRIFT",
         "LATE_OR_OUT_OF_ORDER_EVENT"}


def _problem(where: str, reason: str) -> dict:
    return {"where": where, "reason": reason}


def _field_names(fields, prefix=""):
    for f in fields:
        yield prefix + f["name"]
        if f.get("type") == "object" and f.get("fields"):
            yield from _field_names(f["fields"], prefix + f["name"] + ".")


def _gate(label: str, data: Mapping[str, Any], problems: list) -> None:
    result = privacy.check_upload(json.dumps(data), f"{label}.json")
    for issue in result.issues:
        if issue.severity == "block":
            problems.append(_problem(f"privacy ({label})", f"{issue.check}: {issue.message}"))


def _check_defects(schema: Mapping, config: Mapping, catalog: dict, problems: list, warnings: list) -> None:
    entities = {e["name"]: e for e in schema.get("entities", [])}
    rule_ids = {r.get("rule_id"): r for r in schema.get("rules", [])}
    rel_ids = {r.get("relationship_id") for r in schema.get("relationships", [])}
    mode = config.get("mode", "dataset")
    for n, d in enumerate(config.get("defects", []) or []):
        where = f"defects[{n}] {d.get('id', '')}".strip()
        did = d.get("defect_id")
        if did not in catalog:
            problems.append(_problem(where, f"unknown defect_id {did!r}"))
            continue
        target = d.get("target") or {}
        entity = target.get("entity")
        if entity is None and "relationship" in target:
            entity = next((r["child"] for r in schema.get("relationships", [])
                           if r.get("relationship_id") == target["relationship"]), None)
        if entity is None and len(entities) == 1:
            entity = next(iter(entities))
        if entity is None and "batch" in target:      # a whole batch (BATCH_SIZE_VIOLATION), not one entity
            continue
        if entity not in entities:
            problems.append(_problem(where, f"target entity {entity!r} is not in the schema"))
            continue
        if "field" in target and target["field"] not in set(_field_names(entities[entity]["fields"])):
            problems.append(_problem(where, f"{entity} has no field {target['field']!r}"))
        if "rule" in target:
            rule = rule_ids.get(target["rule"])
            if rule is None:
                problems.append(_problem(where, f"no schema rule {target['rule']!r}"))
            elif rule.get("entity") != entity:
                problems.append(_problem(where, f"rule {target['rule']} belongs to {rule.get('entity')}, not {entity}"))
        if "relationship" in target and target["relationship"] not in rel_ids:
            problems.append(_problem(where, f"no relationship {target['relationship']!r}"))
        if did in BATCH and mode != "pipeline" and did != "LATE_OR_OUT_OF_ORDER_EVENT":
            warnings.append(_problem(where, f"{did} is a pipeline defect; in {mode} mode it is skipped"))
        if "field" in target:
            types = catalog[did].compatible_types.lower()
            f = next((x for x in entities[entity]["fields"] if x["name"] == target["field"]), None)
            if f is not None and types not in ("all", "any") and f.get("type", "") not in types:
                warnings.append(_problem(where, f"{did} is meant for {catalog[did].compatible_types}; "
                                                f"{entity}.{target['field']} is {f.get('type')}"))


def _check_mix(config: Mapping, problems: list) -> None:
    mix = config.get("quality_mix") or {}
    scopes = [("dataset", mix.get("dataset") or {})] + [(f"entities.{k}", v) for k, v in (mix.get("entities") or {}).items()]
    for where, part in scopes:
        if not isinstance(part, Mapping):
            continue
        values = [part.get(k) for k in ("bad_pct", "anomaly_pct", "boundary_valid_pct")]
        numbers = [v for v in values if isinstance(v, (int, float)) and not isinstance(v, bool)]
        for v in numbers:
            if not 0 <= v <= 100:
                problems.append(_problem(f"quality_mix.{where}", f"{v} is not a percentage between 0 and 100"))
        if sum(numbers) > 100:
            problems.append(_problem(f"quality_mix.{where}", f"bad + anomaly + boundary shares add up to {sum(numbers)}%"))


def preflight(schema: Mapping[str, Any], config: Mapping[str, Any], plan: bool = True) -> dict:
    """Check before generating. ``plan=False`` skips the dry run that finds shortfalls and counts."""
    problems: list[dict] = []
    warnings: list[dict] = []
    counts: list[dict] = []
    _gate("schema", schema, problems)
    _gate("config", config, problems)
    try:
        Schema.model_validate(schema)
    except ValidationError as exc:
        problems += [_problem("schema " + ".".join(str(p) for p in e["loc"]), e["msg"]) for e in exc.errors()]
        return {"ok": False, "problems": problems, "warnings": warnings, "counts": counts}
    try:
        Config.model_validate(config)
    except ValidationError as exc:
        problems += [_problem("config " + ".".join(str(p) for p in e["loc"]), e["msg"]) for e in exc.errors()]
        return {"ok": False, "problems": problems, "warnings": warnings, "counts": counts}
    relationships = [r["relationship_id"] for r in schema.get("relationships", [])]
    for r in schema.get("rules", []):
        reason = rules.definition_problem(r, relationships)
        if reason:
            problems.append(_problem(f"rule {r.get('rule_id')}", reason))
    from synthforge.planner.stages import _catalog  # bundled catalog plus our extra defect types
    catalog = _catalog()
    _check_defects(schema, config, catalog, problems, warnings)
    _check_mix(config, problems)
    outputs = config.get("outputs") or {}
    for f in (outputs.get("formats") if isinstance(outputs, Mapping) else None) or []:
        name = normalize_format(f)
        if name not in ENTITY_WRITERS and name not in SCHEMA_WRITERS:
            warnings.append(_problem(f"outputs.formats {f}", "not written (unsupported); listed in skipped_formats"))
    if config.get("mode", "dataset") == "dataset" and not problems:
        try:
            first = schema["entities"][0]["name"] if schema.get("entities") else None
            if first:
                next(iter(generate(schema, config, first)), None)  # builds the layout: every volume problem at once
        except ConfigError as exc:
            problems += [_problem(p.split(":", 1)[0], p.split(":", 1)[1].strip() if ":" in p else p) for p in exc.problems]
        except ValueError as exc:
            problems.append(_problem("generator", str(exc)))
    if plan and not problems and config.get("mode", "dataset") == "dataset":
        counts, shortfalls = _dry_run(schema, config, catalog)
        warnings += shortfalls
    return {"ok": not problems, "problems": problems, "warnings": warnings, "counts": counts}


def _dry_run(schema, config, catalog):
    """Plan on the real clean rows (nothing written): the counts with their maths, and every shortfall."""
    from synthforge.defects import engine
    from synthforge.defects.adapters import config as engine_config, schema as engine_schema
    from synthforge.defects.explain import explain
    from synthforge.planner.stages import _profile

    model, settings = engine_schema.parse_schema(dict(schema)), engine_config.parse_config(dict(config))
    clean = {e.name: list(generate(schema, config, e.name)) for e in model.entities}
    profile = _profile(settings.profile)
    plan = engine.make_plan(model, settings, catalog, clean, profile)
    sizes = {name: len(rows) for name, rows in clean.items()}
    counts = explain(plan.allocation, model, plan.config or settings, profile, sizes)
    shortfalls = [_problem(f"defects {s.rule_id} ({s.defect_id})",
                           f"asked for {s.requested}, can place {s.actual}: {s.reason}") for s in plan.shortfalls]
    return counts, shortfalls


def _load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("config", type=Path)
    ap.add_argument("--schema", type=Path, help="schema file (default: the config's schema.path)")
    args = ap.parse_args(argv)
    config = _load(args.config)
    schema_path = args.schema or Path((config.get("schema") or {}).get("path", ""))
    if not schema_path.is_file():
        schema_path = args.config.parent / schema_path.name
    report = preflight(_load(schema_path), config)
    print(json.dumps(report, indent=2, default=str))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())

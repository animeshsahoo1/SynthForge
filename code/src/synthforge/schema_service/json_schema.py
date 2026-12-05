"""Import JSON Schema (draft 7 / 2019-09 / 2020-12) into the canonical ``Schema``.

The same node converter is used by the OpenAPI importer (an OpenAPI 3 schema is a JSON Schema subset).
JSON Schema cannot say everything the canonical model can: keys, event-stream settings and cross-field
rules are guessed from names and descriptions, or listed in the report, so nothing is silent.

Extensions read when present: ``x-minimum`` / ``x-maximum`` (bounds of date and timestamp fields),
``x-scale`` (decimal places), ``x-unique``, ``x-primary-key``, ``x-entity``, ``x-rules``.
"""

from __future__ import annotations

import json
import re
from typing import Any, Mapping, Optional

from ._infer import (guess_primary_key, guess_stream, is_version, name_and_version_from_id, rules_from_description,
                     rules_from_list, snake)
from .canonical import SchemaImportError, load_canonical
from .result import ImportReport, ImportResult

_FORMATS = {"uuid": "uuid", "email": "email", "date-time": "timestamp", "date": "date",
            "uri": "url", "url": "url", "iri": "url"}
_NOT_IMPORTED = ("not", "if", "then", "else", "patternProperties", "dependencies", "dependentRequired",
                 "dependentSchemas", "contains", "propertyNames", "unevaluatedProperties")
_MAX_DEPTH = 40


class Context:
    """The whole document (to follow ``$ref``) and the report."""

    def __init__(self, doc: Mapping, report: ImportReport):
        self.doc, self.report = doc, report
        self._active: list[str] = []

    def resolve(self, node: Any, path: str) -> Any:
        """Follow ``$ref`` (inside this file only). Sibling keys of the ref are kept."""
        seen = 0
        while isinstance(node, Mapping) and "$ref" in node:
            ref = node["$ref"]
            if not isinstance(ref, str) or not ref.startswith("#"):
                raise SchemaImportError([f"{path}: $ref {ref!r} points outside this file; only '#/...' references are supported"])
            seen += 1
            if seen > _MAX_DEPTH:
                raise SchemaImportError([f"{path}: $ref chain is too long"])
            target: Any = self.doc
            for part in [p for p in ref[1:].split("/") if p]:
                part = part.replace("~1", "/").replace("~0", "~")
                if isinstance(target, Mapping) and part in target:
                    target = target[part]
                elif isinstance(target, list) and part.isdigit() and int(part) < len(target):
                    target = target[int(part)]
                else:
                    raise SchemaImportError([f"{path}: $ref {ref!r} does not exist in this file"])
            node = {**target, **{k: v for k, v in node.items() if k != "$ref"}} if isinstance(target, Mapping) else target
        return node

    def enter(self, key: str, path: str) -> None:
        if key in self._active or len(self._active) > _MAX_DEPTH:
            raise SchemaImportError([f"{path}: recursive schema ({key}); a generator needs a finite shape"])
        self._active.append(key)

    def leave(self) -> None:
        self._active.pop()


def _merged(ctx: Context, node: Mapping, path: str) -> dict:
    """Fold ``allOf`` into one node; drop ``null`` from ``anyOf``/``oneOf``. Returns the node with ``_nullable`` set."""
    node = dict(node)
    nullable = bool(node.pop("nullable", False))
    parts = [ctx.resolve(p, path) for p in node.pop("allOf", [])]
    for key in ("anyOf", "oneOf"):
        branches = [ctx.resolve(b, path) for b in node.pop(key, [])]
        real = [b for b in branches if not (isinstance(b, Mapping) and b.get("type") == "null")]
        nullable = nullable or len(real) < len(branches)
        if len(real) > 1:
            ctx.report.skip(f"{path}: {key} has {len(real)} alternatives; only the first one was imported")
        parts += real[:1]
    out: dict = {}
    for part in parts + [node]:
        part = ctx.resolve(part, path)
        for k, v in part.items():
            if k == "properties":
                out.setdefault("properties", {}).update(v)
            elif k == "required":
                out["required"] = list(dict.fromkeys(list(out.get("required", [])) + list(v)))
            else:
                out[k] = v
    out["_nullable"] = nullable
    return out


def _type_of(node: Mapping, path: str, nullable: list) -> str:
    t = node.get("type")
    if isinstance(t, list):
        if "null" in t:
            nullable.append(True)
        t = next((x for x in t if x != "null"), None)
    if t is None:
        if "properties" in node:
            return "object"
        if "items" in node:
            return "array"
        values = node.get("enum") or ([node["const"]] if "const" in node else [])
        if values and all(isinstance(v, str) for v in values):
            return "string"
        if values and all(isinstance(v, int) and not isinstance(v, bool) for v in values):
            return "integer"
        raise SchemaImportError([f"{path}: no 'type' and nothing to infer one from"])
    return t


def _number_bounds(node: Mapping, spec: dict, integer: bool, path: str, report: ImportReport) -> None:
    for side, key, ex_key, step in (("min", "minimum", "exclusiveMinimum", 1), ("max", "maximum", "exclusiveMaximum", -1)):
        value, exclusive = node.get(key), node.get(ex_key)
        if exclusive is True:          # draft 4 / OpenAPI 3.0: a flag next to the bound
            exclusive = value
        elif exclusive is False or isinstance(exclusive, bool):
            exclusive = None
        if isinstance(exclusive, (int, float)):
            value = exclusive + step if integer else exclusive
            if not integer:
                report.guess(f"{path}: exclusive {side}imum {exclusive} imported as an inclusive bound")
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            spec[side] = value


def _decimal_scale(node: Mapping, spec: dict) -> None:
    scale = node.get("x-scale")
    if scale is None and isinstance(node.get("multipleOf"), (int, float)) and 0 < node["multipleOf"] < 1:
        text = f"{node['multipleOf']:.10f}".rstrip("0")
        scale = len(text.split(".")[1])
    if isinstance(scale, int) and not isinstance(scale, bool):
        spec["scale"] = scale


def convert_node(ctx: Context, raw: Any, path: str, required: bool = False) -> dict:
    """One JSON Schema node -> a canonical field spec (without a name)."""
    report = ctx.report
    node = ctx.resolve(raw, path)
    if not isinstance(node, Mapping):
        raise SchemaImportError([f"{path}: a schema is an object, found {type(node).__name__}"])
    ref = raw.get("$ref") if isinstance(raw, Mapping) else None
    ctx.enter(ref or path, path)
    try:
        node = _merged(ctx, node, path)
        nullable: list = [node.pop("_nullable")] if node.get("_nullable") else []
        node.pop("_nullable", None)
        kind = _type_of(node, path, nullable)
        for key in _NOT_IMPORTED:
            if key in node:
                report.skip(f"{path}: '{key}' cannot be imported (the canonical model has no equivalent)")
        spec: dict[str, Any] = {"required": bool(required and not nullable)}
        if node.get("description"):
            spec["description"] = str(node["description"]).strip()
        if "default" in node:
            spec["default"] = node["default"]
        if node.get("x-unique") is True:
            spec["unique"] = True
        enum = node.get("enum") if isinstance(node.get("enum"), list) else ([node["const"]] if "const" in node else None)

        if kind == "string":
            fmt = node.get("format")
            if fmt in _FORMATS and not enum:
                spec["type"] = _FORMATS[fmt]
            else:
                if fmt and fmt not in _FORMATS:
                    report.skip(f"{path}: format '{fmt}' is not known; imported as plain text")
                spec["type"] = "category" if enum else "string"
            if enum:
                spec["enum"] = list(enum)
            for src, dst in (("minLength", "min_length"), ("maxLength", "max_length"), ("pattern", "pattern")):
                if node.get(src) is not None:
                    spec[dst] = node[src]
            if spec["type"] == "string" and "pattern" not in spec and spec.get("max_length", 0) >= 200:
                spec["type"] = "text"
                report.guess(f"{path}: a long string with no pattern ({spec['max_length']} characters at most) read as free text")
            if spec["type"] in ("date", "timestamp"):
                for src, dst in (("x-minimum", "min"), ("x-maximum", "max")):
                    if isinstance(node.get(src), str):
                        spec[dst] = node[src]
                if "min" not in spec or "max" not in spec:
                    report.guess(f"{path}: no date range in the schema (JSON Schema and OpenAPI cannot hold one); "
                                 "the generator's default range is used until you set min and max")
        elif kind in ("integer", "number"):
            spec["type"] = "integer" if kind == "integer" else "decimal"
            _number_bounds(node, spec, kind == "integer", path, report)
            if kind == "number":
                _decimal_scale(node, spec)
            if enum:
                spec["enum"] = list(enum)
        elif kind == "boolean":
            spec["type"] = "boolean"
        elif kind == "array":
            if "items" not in node:
                raise SchemaImportError([f"{path}: array without 'items'"])
            spec["type"] = "array"
            spec["items"] = convert_node(ctx, node["items"], f"{path}[]")
            spec["items"].pop("required", None)
            if node.get("uniqueItems") is True:
                spec["unique_items"] = True
            for src, dst in (("minItems", "min_items"), ("maxItems", "max_items")):
                if node.get(src) is not None:
                    spec[dst] = node[src]
        elif kind == "object":
            spec["type"] = "object"
            spec["fields"] = convert_properties(ctx, node, path)
            if not spec["fields"]:
                raise SchemaImportError([f"{path}: an object with no 'properties' cannot be generated"])
        else:
            raise SchemaImportError([f"{path}: type '{kind}' is not supported"])
        if nullable:
            report.guess(f"{path}: may be null in the schema; imported as an optional field")
        return spec
    finally:
        ctx.leave()


def convert_properties(ctx: Context, node: Mapping, path: str) -> list[dict]:
    props = node.get("properties") or {}
    required = node.get("required") or []
    for name in required:
        if name not in props:
            ctx.report.skip(f"{path}: 'required' lists '{name}', which is not defined under properties")
    return [{"name": name, **convert_node(ctx, sub, f"{path}.{name}" if path else name, name in required)}
            for name, sub in props.items()]


def build_entity(ctx: Context, name: str, node: Mapping, path: str, description: str = "") -> dict:
    """An object schema -> a canonical entity, with a guessed key and (for event data) a stream block."""
    merged = _merged(ctx, ctx.resolve(node, path), path)
    fields = convert_properties(ctx, merged, name)
    if not fields:
        raise SchemaImportError([f"{path}: no properties, so no fields to generate"])
    key = merged.get("x-primary-key")
    key = [key] if isinstance(key, str) else key
    key = list(key) if isinstance(key, list) else guess_primary_key(name, fields, ctx.report)
    entity: dict[str, Any] = {"name": name, "description": str(merged.get("description") or description).strip(),
                              "primary_key": key, "fields": fields}
    stream = merged.get("x-stream") if isinstance(merged.get("x-stream"), Mapping) else guess_stream(name, fields, key, ctx.report)
    if stream:
        entity["stream"] = dict(stream)
    return entity


def import_json_schema(text: str, schema_id: Optional[str] = None, entity_name: Optional[str] = None) -> ImportResult:
    """Parse JSON Schema text. Raises ``SchemaImportError`` for broken JSON, unsupported or unfinished schemas."""
    try:
        doc = json.loads(text)
    except json.JSONDecodeError as exc:
        raise SchemaImportError([f"(json) line {exc.lineno}: {exc.msg}"]) from exc
    return import_json_schema_doc(doc, schema_id, entity_name)


def import_json_schema_doc(doc: Any, schema_id: Optional[str] = None, entity_name: Optional[str] = None) -> ImportResult:
    if not isinstance(doc, dict):
        raise SchemaImportError([f"(json) a schema is an object, found {type(doc).__name__}"])
    report = ImportReport()
    ctx = Context(doc, report)
    id_name, id_version = name_and_version_from_id(str(doc.get("$id") or doc.get("id") or ""))
    name = snake(entity_name or doc.get("x-entity") or id_name or doc.get("title") or "records")
    if not (entity_name or doc.get("x-entity")):
        report.guess(f"entity named '{name}' (JSON Schema has no table name); rename it if your config uses another name")

    defs = doc.get("$defs") or doc.get("definitions") or {}
    entities: list[dict] = []
    if "properties" in doc or "allOf" in doc:
        entities.append(build_entity(ctx, name, doc, "(root)"))
    else:
        for def_name, sub in defs.items():
            resolved = ctx.resolve(sub, def_name)
            if isinstance(resolved, Mapping) and ("properties" in resolved or "allOf" in resolved):
                entities.append(build_entity(ctx, snake(def_name), resolved, def_name))
        if not entities:
            raise SchemaImportError(["(schema): JSON Schema has no object with 'properties' to turn into an entity"])
        report.guess("each object under $defs was imported as its own entity")

    rules: list[dict] = []
    used: set[str] = set()
    for entity in entities:
        names = {f["name"] for f in entity["fields"]}
        rules += rules_from_list(doc.get("x-rules"), entity["name"], names, report, used) if len(entities) == 1 else []
        rules += rules_from_description(doc.get("description", ""), entity["name"], names, report, used) \
            if len(entities) == 1 else []
    version = doc.get("version") or id_version
    if not version:
        m = re.search(r"\b(\d+\.\d+\.\d+)\b", str(doc.get("title", "")))
        version = m.group(1) if m else None
    if not version or not is_version(str(version)):
        report.guess("schema_version not found; set to 1.0.0")
        version = "1.0.0"
    data = {"schema_id": schema_id or id_name or name, "schema_version": str(version).lstrip("v"),
            "title": str(doc.get("title") or ""), "description": str(doc.get("description") or "").strip(),
            "entities": entities, "relationships": [], "rules": rules}
    report.skip("relationships between entities are not part of JSON Schema; add them in the schema designer") \
        if len(entities) > 1 else None
    return ImportResult(load_canonical(data), report)


__all__ = ["Context", "build_entity", "convert_node", "convert_properties", "import_json_schema", "import_json_schema_doc"]

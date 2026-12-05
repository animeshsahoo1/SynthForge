"""Import an OpenAPI 3 contract (YAML or JSON) into the canonical ``Schema``.

Entities are the schemas used as request bodies and as 2xx response bodies (``AppointmentRequest`` becomes
``appointment_request``). Error and batch-result wrappers (4xx, 207) are not data to generate, so they are listed in
the report. The endpoints are kept in ``schema.api``. Rules come from ``x-rules`` (``end_time > start_time``).
"""

from __future__ import annotations

import json
from typing import Any, Mapping, Optional

from ._infer import is_version, rules_from_list, snake
from .canonical import SchemaImportError, load_canonical
from .json_schema import Context, build_entity
from .result import ImportReport, ImportResult

_METHODS = ("get", "post", "put", "patch", "delete")


def parse_document(text: str) -> Any:
    """YAML or JSON text -> Python data, with errors in the importer's own format."""
    if text.lstrip().startswith("{"):
        try:
            return json.loads(text)
        except json.JSONDecodeError as exc:
            raise SchemaImportError([f"(json) line {exc.lineno}: {exc.msg}"]) from exc
    try:
        import yaml
    except ImportError as exc:  # pragma: no cover - pyyaml is in requirements.txt
        raise SchemaImportError(["(yaml) PyYAML is not installed; pip install pyyaml"]) from exc
    try:
        return yaml.safe_load(text)
    except yaml.YAMLError as exc:
        mark = getattr(exc, "problem_mark", None)
        where = f"line {mark.line + 1}: " if mark else ""
        raise SchemaImportError([f"(yaml) {where}{getattr(exc, 'problem', None) or 'cannot be read'}"]) from exc


def _json_body(content: Any) -> Optional[Mapping]:
    """The schema of the JSON body (application/json or any +json type)."""
    if not isinstance(content, Mapping):
        return None
    for media, body in content.items():
        if (media == "application/json" or str(media).endswith("+json")) and isinstance(body, Mapping):
            return body.get("schema")
    return None


def _ref_name(schema: Any) -> Optional[str]:
    ref = schema.get("$ref") if isinstance(schema, Mapping) else None
    return snake(ref.rsplit("/", 1)[-1]) if isinstance(ref, str) else None


def _batch_items(ctx: Context, schema: Mapping) -> Optional[tuple[Mapping, Mapping]]:
    """An inline ``{items: [ref]}`` wrapper -> (the items schema, the array node)."""
    node = ctx.resolve(schema, "(request)")
    props = node.get("properties") if isinstance(node, Mapping) else None
    arrays = [p for p in (props or {}).values() if isinstance(p, Mapping) and p.get("type") == "array" and "items" in p]
    return (arrays[0]["items"], arrays[0]) if len(arrays) == 1 and "$ref" not in schema else None


def import_openapi(text: str, schema_id: Optional[str] = None) -> ImportResult:
    doc = parse_document(text)
    if not isinstance(doc, dict):
        raise SchemaImportError(["(openapi) the document is not an object"])
    if str(doc.get("swagger", "")).startswith("2"):
        raise SchemaImportError(["(openapi) Swagger 2.0 is not supported; convert it to OpenAPI 3.x"])
    if not str(doc.get("openapi", "")).startswith("3"):
        raise SchemaImportError(["(openapi) 'openapi: 3.x.x' is missing"])
    report = ImportReport()
    ctx = Context(doc, report)
    components = (doc.get("components") or {}).get("schemas") or {}
    info = doc.get("info") or {}

    entities: dict[str, dict] = {}     # name -> entity, in the order they are found
    endpoints: list[dict] = []
    skipped_wrappers: list[str] = []

    def add(raw: Mapping, name: str, description: str, path: str) -> str:
        if name not in entities:
            entities[name] = build_entity(ctx, name, raw, path, description)
        return name

    for url, item in (doc.get("paths") or {}).items():
        for method in _METHODS:
            op = (item or {}).get(method)
            if not isinstance(op, Mapping):
                continue
            label = f"{method.upper()} {url}"
            slug = snake(op.get("operationId") or f"{method}_{url}")
            endpoint: dict[str, Any] = {"method": method.upper(), "path": url, "responses": {}}
            body = _json_body((ctx.resolve(op.get("requestBody") or {}, label)).get("content"))
            if body is not None:
                wrapped = _batch_items(ctx, body)
                if wrapped:
                    inner, array = wrapped
                    name = add(inner, _ref_name(inner) or f"{slug}_item", f"Request body item of {label}.", f"{label} request")
                    lo, hi = array.get("minItems"), array.get("maxItems")
                    span = f" ({lo}-{hi} items)" if lo is not None and hi is not None else ""
                    endpoint["request"] = f'{{"items": [{name}, ...]}}{span}'
                else:
                    endpoint["request"] = add(body, _ref_name(body) or f"{slug}_request",
                                              f"Request body for {label}.", f"{label} request")
            for status, response in (op.get("responses") or {}).items():
                schema = _json_body((ctx.resolve(response or {}, label)).get("content"))
                if schema is None:
                    continue
                status = str(status)
                ref = _ref_name(schema)
                if status in ("200", "201", "202"):
                    endpoint["responses"][status] = add(schema, ref or f"{slug}_response",
                                                        f"{status} response body for {label}.", f"{label} {status}")
                else:
                    endpoint["responses"][status] = ref or f"{slug}_{status}"
                    skipped_wrappers.append(f"{ref or status} ({status} response of {label})")
            endpoints.append(endpoint)

    if not entities:
        for comp_name, sub in components.items():
            resolved = ctx.resolve(sub, comp_name)
            if isinstance(resolved, Mapping) and "properties" in resolved:
                add(sub, snake(comp_name), "", comp_name)
        if not entities:
            raise SchemaImportError(["(openapi) no request or response schema with properties was found"])
        report.guess("no usable paths: every object under components.schemas was imported as an entity")
    if skipped_wrappers:
        report.skip("not imported as data (the runner builds these): " + "; ".join(dict.fromkeys(skipped_wrappers)))

    rules: list[dict] = []
    used: set[str] = set()
    for comp_name, sub in components.items():
        name = snake(comp_name)
        if name in entities and isinstance(sub, Mapping) and "x-rules" in sub:
            names = {f["name"] for f in entities[name]["fields"]}
            rules += rules_from_list(sub["x-rules"], name, names, report, used)
    version = str(info.get("version") or "")
    if not is_version(version):
        report.guess("info.version not found; schema_version set to 1.0.0")
        version = "1.0.0"
    data: dict[str, Any] = {
        "schema_id": schema_id or snake(str(info.get("title") or "api").split("(")[0]),
        "schema_version": version.lstrip("v"), "title": str(info.get("title") or ""),
        "description": " ".join(str(info.get("description") or "").split()),
        "entities": list(entities.values()), "relationships": [], "rules": rules,
        "api": {"endpoints": endpoints}}
    return ImportResult(load_canonical(data), report)


__all__ = ["import_openapi", "parse_document"]

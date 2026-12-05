"""Import a CSV data dictionary (one row per field) or a CSV template (a header plus sample rows).

Data dictionary columns (any order, extra columns are listed in the report; only the first two are needed):
``field_name, data_type, required, unique, min_length, max_length, min_value, max_value, pattern, allowed_values,
array_min_items, array_max_items, csv_delimiter, default, rules, description`` (also ``scale``, ``semantic_type``).
``allowed_values`` are separated by ``|``. The ``rules`` column only names rules (``R01, R03``); the rule itself
is prose in the description, so each one is listed in the report to be added in the rule designer.

A template has no types. They are guessed from the sample values, and every guess is in the report.
"""

from __future__ import annotations

import csv
import io
import re
from typing import Any, Optional

from synthforge.model.schema import FieldType

from ._infer import guess_primary_key, snake
from .canonical import SchemaImportError, load_canonical
from .result import ImportReport, ImportResult

VALID_TYPES = ["integer", "decimal", "boolean", "string", "text", "date", "timestamp", "uuid", "email", "url",
               "category", "array", "object"]
_ALIASES = {"int": "integer", "bigint": "integer", "number": "decimal", "float": "decimal", "double": "decimal",
            "numeric": "decimal", "bool": "boolean", "datetime": "timestamp", "date-time": "timestamp",
            "varchar": "string", "char": "string", "str": "string", "enum": "category", "list": "array"}
_TRUE, _FALSE = {"true", "yes", "y", "1", "t"}, {"false", "no", "n", "0", "f"}
_KNOWN = {"field_name", "data_type", "required", "unique", "min_length", "max_length", "min_value", "max_value",
          "pattern", "allowed_values", "array_min_items", "array_max_items", "csv_delimiter", "default", "rules",
          "description", "scale", "semantic_type"}
_RE_INT = re.compile(r"^-?\d+$")
_RE_DEC = re.compile(r"^-?\d*\.\d+$")
_RE_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_RE_TS = re.compile(r"^\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}(:\d{2}(\.\d+)?)?(Z|[+-]\d{2}:?\d{2})?$")
_RE_UUID = re.compile(r"^[0-9a-fA-F]{8}-([0-9a-fA-F]{4}-){3}[0-9a-fA-F]{12}$")
_RE_EMAIL = re.compile(r"^[^@\s,]+@[^@\s,]+\.[^@\s,]+$")
_RE_URL = re.compile(r"^https?://\S+$")


def _rows(text: str) -> tuple[list[str], list[dict[str, str]]]:
    sample = text[:4096]
    delimiter = ";" if sample.split("\n", 1)[0].count(";") > sample.split("\n", 1)[0].count(",") else ","
    try:
        reader = csv.reader(io.StringIO(text), delimiter=delimiter)
        grid = [r for r in reader if any(c.strip() for c in r)]
    except csv.Error as exc:
        raise SchemaImportError([f"(csv) {exc}"]) from exc
    if not grid:
        raise SchemaImportError(["(csv) the file has no rows"])
    header = [h.strip() for h in grid[0]]
    if len(set(header)) != len(header) or "" in header:
        raise SchemaImportError(["(csv) the header row has an empty or repeated column name"])
    rows = []
    for number, cells in enumerate(grid[1:], 2):
        if len(cells) > len(header):
            raise SchemaImportError([f"(csv) row {number}: {len(cells)} values but the header has {len(header)} columns"])
        rows.append({h: (cells[i].strip() if i < len(cells) else "") for i, h in enumerate(header)})
    return header, rows


def is_dictionary(text: str) -> bool:
    first = text.lstrip("﻿ \t\r\n").split("\n", 1)[0].lower().replace(";", ",")
    columns = {c.strip() for c in first.split(",")}
    return {"field_name", "data_type"} <= columns


# ---- data dictionary ------------------------------------------------------------------------------

def _flag(value: str, where: str, problems: list[str], default: bool = False) -> bool:
    v = value.strip().lower()
    if not v:
        return default
    if v in _TRUE:
        return True
    if v in _FALSE:
        return False
    problems.append(f"{where}: '{value}' is not true or false")
    return default


def _whole(value: str, where: str, problems: list[str]) -> Optional[int]:
    if not value.strip():
        return None
    if _RE_INT.match(value.strip()) and int(value) >= 0:
        return int(value)
    problems.append(f"{where}: '{value}' is not a whole number")
    return None


def _number(value: str, where: str, problems: list[str]) -> Optional[float]:
    if not value.strip():
        return None
    try:
        n = float(value)
        return int(n) if _RE_INT.match(value.strip()) else n
    except ValueError:
        problems.append(f"{where}: '{value}' is not a number")
        return None


def _typed_default(value: str, kind: str, where: str, problems: list[str]) -> Any:
    if kind == "boolean":
        return _flag(value, where, problems)
    if kind == "integer":
        n = _number(value, where, problems)
        return int(n) if n is not None else None
    if kind == "decimal":
        return _number(value, where, problems)
    return value


def import_data_dictionary(text: str, name: str = "records", schema_id: Optional[str] = None, stem: str = "records") -> ImportResult:
    header, rows = _rows(text)
    report = ImportReport()
    missing = [c for c in ("field_name", "data_type") if c not in header]
    if missing:
        raise SchemaImportError([f"(csv) the data dictionary needs the column(s): {', '.join(missing)}"])
    extra = [c for c in header if c not in _KNOWN]
    if extra:
        report.skip(f"columns not used: {', '.join(extra)}")
    problems: list[str] = []
    fields: list[dict] = []
    seen: set[str] = set()
    rule_fields: dict[str, list[str]] = {}
    for number, row in enumerate(rows, 2):
        field_name = row["field_name"]
        where = f"row {number} ({field_name or 'no name'})"
        if not field_name:
            problems.append(f"row {number}: field_name is empty")
            continue
        if field_name in seen:
            problems.append(f"{where}: field_name appears twice")
            continue
        seen.add(field_name)
        raw_type = row["data_type"].strip().lower()
        kind = _ALIASES.get(raw_type, raw_type)
        if kind not in VALID_TYPES:
            problems.append(f"{where}: data_type '{row['data_type']}' is not one of {', '.join(VALID_TYPES)}")
            continue
        if kind != raw_type:
            report.guess(f"{field_name}: data_type '{raw_type}' read as '{kind}'")
        spec: dict[str, Any] = {"name": field_name, "type": kind,
                                "required": _flag(row.get("required", ""), f"{where} required", problems)}
        if _flag(row.get("unique", ""), f"{where} unique", problems):
            spec["unique"] = True
        allowed = [v.strip() for v in row.get("allowed_values", "").split("|") if v.strip()]
        for column, key in (("min_length", "min_length"), ("max_length", "max_length")):
            n = _whole(row.get(column, ""), f"{where} {column}", problems)
            if n is not None:
                spec[key] = n
        numeric = kind in ("integer", "decimal")
        for column, key in (("min_value", "min"), ("max_value", "max")):
            value = row.get(column, "").strip()
            if value:
                spec[key] = _number(value, f"{where} {column}", problems) if numeric else value
        if row.get("pattern"):
            spec["pattern"] = row["pattern"]
        if row.get("scale"):
            scale = _whole(row["scale"], f"{where} scale", problems)
            if scale is not None:
                spec["scale"] = scale
        if row.get("semantic_type"):
            spec["semantic_type"] = row["semantic_type"]
        if kind == "category":
            if not allowed:
                problems.append(f"{where}: a category needs allowed_values (values separated by |)")
            spec["enum"] = allowed
        elif kind == "array":
            spec["items"] = ({"type": "category", "enum": allowed} if allowed else {"type": "string"})
            if not allowed:
                report.guess(f"{field_name}: array items have no allowed_values; read as text")
            for column, key in (("array_min_items", "min_items"), ("array_max_items", "max_items")):
                n = _whole(row.get(column, ""), f"{where} {column}", problems)
                if n is not None:
                    spec[key] = n
            spec["csv_delimiter"] = row.get("csv_delimiter") or "|"
        elif kind == "object":
            problems.append(f"{where}: an object has nested fields, which a flat dictionary cannot hold; use JSON Schema or canonical JSON")
        elif allowed:
            spec["enum"] = allowed
        if row.get("default", "") != "":
            spec["default"] = _typed_default(row["default"], kind, f"{where} default", problems)
        if row.get("description"):
            spec["description"] = row["description"]
        for rule_id in re.findall(r"R\d+", row.get("rules", "")):
            rule_fields.setdefault(rule_id, []).append(field_name)
        fields.append(spec)
    if problems:
        raise SchemaImportError(problems)
    if not fields:
        raise SchemaImportError(["(csv) the data dictionary has no fields"])
    for rule_id, names in sorted(rule_fields.items()):
        report.skip(f"{rule_id}: named on {', '.join(names)} but not defined in the file; add it in the rule designer")
    entity_name = snake(name)
    report.guess(f"entity named '{entity_name}' (a dictionary has no table name); rename it if your config uses another name")
    key = [f["name"] for f in fields if f.get("unique") and f.get("required")
           and (f["name"] == "id" or f["name"].endswith("_id"))][:1]
    if key:
        report.guess(f"{entity_name}: primary key {key[0]} guessed (the first required, unique field ending in _id)")
    else:
        report.skip(f"{entity_name}: no primary key found; set one in the schema designer if you need it")
    entity = {"name": entity_name, "description": "", "primary_key": key, "fields": fields}
    data = {"schema_id": schema_id or snake(stem), "schema_version": "1.0.0", "title": "", "description": "",
            "entities": [entity], "relationships": [], "rules": []}
    report.guess("schema_version set to 1.0.0 (a dictionary has none)")
    return ImportResult(load_canonical(data), report)


# ---- template (sample rows) -----------------------------------------------------------------------

def _guess_type(values: list[str]) -> tuple[FieldType, Optional[str]]:
    """The type that fits every non-empty sample value, and the delimiter when it is a list."""
    if not values:
        return "string", None
    low = {v.lower() for v in values}
    if low <= _TRUE | _FALSE and low & {"true", "false", "yes", "no"}:
        return "boolean", None
    checks = [("uuid", _RE_UUID), ("email", _RE_EMAIL), ("url", _RE_URL), ("timestamp", _RE_TS),
              ("date", _RE_DATE), ("integer", _RE_INT)]
    for kind, rx in checks:
        if all(rx.match(v) for v in values):
            return kind, None  # type: ignore[return-value]
    if all(_RE_INT.match(v) or _RE_DEC.match(v) for v in values):
        return "decimal", None
    if any("|" in v for v in values) and all(re.fullmatch(r"[^\s|]+(\|[^\s|]+)*", v) for v in values):
        return "array", "|"
    return "string", None


def import_template(text: str, name: str = "records", schema_id: Optional[str] = None, stem: str = "records") -> ImportResult:
    header, rows = _rows(text)
    report = ImportReport()
    if not rows:
        raise SchemaImportError(["(csv) a template needs at least one row of sample values to guess the types from"])
    fields: list[dict] = []
    for column in header:
        values = [r[column] for r in rows if r[column]]
        kind, delimiter = _guess_type(values)
        spec: dict[str, Any] = {"name": column, "type": kind, "required": len(values) == len(rows)}
        if kind == "array":
            spec["items"] = {"type": "string"}
            spec["csv_delimiter"] = delimiter
        fields.append(spec)
        report.guess(f"{column}: read as {kind}" + (f" (values separated by {delimiter})" if delimiter else "")
                     + ("" if spec["required"] else ", optional (some samples are empty)"))
    report.skip("a template has no ranges, patterns, allowed values or rules; add them in the schema designer, "
                "or import a data dictionary instead")
    entity_name = snake(name)
    report.guess(f"entity named '{entity_name}' (a template has no table name); rename it if your config uses another name")
    entity = {"name": entity_name, "description": "", "primary_key": [], "fields": fields}
    entity["primary_key"] = guess_primary_key(entity_name, fields, report)
    if not entity["primary_key"]:  # a first column that is an id with all different sample values
        first = fields[0]
        distinct = {r[first["name"]] for r in rows}
        if first["required"] and len(distinct) == len(rows) and first["name"].endswith("id"):
            entity["primary_key"] = [first["name"]]
            report.guess(f"{entity_name}: primary key {first['name']} guessed (first column, an id, different in every sample row)")
    data = {"schema_id": schema_id or snake(stem), "schema_version": "1.0.0", "title": "", "description": "",
            "entities": [entity], "relationships": [], "rules": []}
    return ImportResult(load_canonical(data), report)


def import_csv(text: str, name: Optional[str] = None, schema_id: Optional[str] = None,
               stem: str = "records") -> ImportResult:
    """``name`` is the entity name, ``stem`` (the file name) names the schema and is the entity name when none is given."""
    return (import_data_dictionary if is_dictionary(text) else import_template)(text, name or stem, schema_id, stem)


__all__ = ["import_csv", "import_data_dictionary", "import_template", "is_dictionary"]

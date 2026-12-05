"""Writers (module 3, Output and runner).

Per-entity formats (csv, json, jsonl, xml): write_entity(fmt, path, entity, rows) -> FileInfo
Whole-schema formats: write_sql (sql_insert), write_xlsx (one workbook, a sheet per entity),
write_sqlite (database file), write_postgres (PostgreSQL script): fn(path, schema, rows_for) -> FileInfo
File names follow the organisers' samples: schema_file_stem(fmt, schema).

`entity` and `schema` are dicts in the organisers' canonical JSON shape.
Rows are dicts; keys starting with '_' are metadata and never written; an absent key
means the field is missing (JSON omits it, CSV leaves the cell empty); None means null.
Writers never change values, so injected defects reach the files exactly as planned.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Callable, Iterable, Mapping

from .base import FileInfo, sha256_file
from .sql_insert import entity_order, write_sql
from .sql_checks import run_sqlite_checks, write_sql_checks
from .tables import write_postgres, write_sqlite
from .text_formats import write_csv, write_json, write_jsonl
from .xlsx import workbook_name, write_xlsx
from .xml_format import write_xml

EntityWriter = Callable[[Path, Mapping[str, Any], Iterable[Mapping[str, Any]]], FileInfo]

ENTITY_WRITERS: dict[str, EntityWriter] = {
    "csv": write_csv,
    "json": write_json,
    "jsonl": write_jsonl,
    "xml": write_xml,
}
EXTENSIONS = {"csv": "csv", "json": "json", "jsonl": "jsonl", "sql_insert": "sql", "sqlite": "sqlite",
              "postgres": "sql", "xlsx": "xlsx", "xml": "xml"}
SCHEMA_WRITERS = {"sql_insert": write_sql, "xlsx": write_xlsx, "sqlite": write_sqlite, "postgres": write_postgres}
FORMAT_ALIASES = {"sql": "sql_insert", "excel": "xlsx", "xls": "xlsx"}   # names people use -> sample names


def normalize_format(fmt: str) -> str:
    name = str(fmt).strip().lower()
    return FORMAT_ALIASES.get(name, name)


def schema_file_stem(fmt: str, schema: Mapping[str, Any]) -> str:
    """retail_orders_inserts (sql_insert), retail_orders or registrations (xlsx), <schema_id> otherwise."""
    sid = str(schema.get("schema_id") or "data")
    if fmt == "sql_insert":
        return f"{sid}_inserts"
    if fmt == "xlsx":
        return workbook_name(schema)
    return sid
SUPPORTED_FORMATS = tuple(ENTITY_WRITERS) + tuple(SCHEMA_WRITERS)
CHECK_PACK_FORMATS = ("sqlite", "postgres")   # these also get output/data/<fmt>/<schema_id>.checks.sql


def write_entity(fmt: str, path: Path, entity: Mapping[str, Any],
                 rows: Iterable[Mapping[str, Any]]) -> FileInfo:
    try:
        writer = ENTITY_WRITERS[fmt]
    except KeyError:
        raise ValueError(f"unknown per-entity format {fmt!r}; supported: {sorted(ENTITY_WRITERS)}") from None
    return writer(Path(path), entity, rows)


__all__ = ["FileInfo", "write_entity", "write_sql", "write_xlsx", "write_xml", "write_sqlite", "write_postgres", "write_sql_checks", "run_sqlite_checks", "entity_order", "sha256_file",
           "ENTITY_WRITERS", "SCHEMA_WRITERS", "CHECK_PACK_FORMATS", "EXTENSIONS", "SUPPORTED_FORMATS",
           "FORMAT_ALIASES", "normalize_format", "schema_file_stem"]

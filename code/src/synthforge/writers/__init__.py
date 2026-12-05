"""Writers (module 3, Output and runner).

Per-entity formats: write_entity(fmt, path, entity, rows) -> FileInfo
All-entities formats: write_sql (SQL INSERT), write_sqlite (database file),
write_postgres (PostgreSQL script): fn(path, schema, rows_for) -> FileInfo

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
from .xlsx import write_xlsx
from .xml_format import write_xml

EntityWriter = Callable[[Path, Mapping[str, Any], Iterable[Mapping[str, Any]]], FileInfo]

ENTITY_WRITERS: dict[str, EntityWriter] = {
    "csv": write_csv,
    "json": write_json,
    "jsonl": write_jsonl,
    "xlsx": write_xlsx,
    "xml": write_xml,
}
EXTENSIONS = {"csv": "csv", "json": "json", "jsonl": "jsonl", "sql": "sql", "sqlite": "sqlite", "postgres": "sql",
              "xlsx": "xlsx", "xml": "xml"}
SCHEMA_WRITERS = {"sql": write_sql, "sqlite": write_sqlite, "postgres": write_postgres}
SUPPORTED_FORMATS = tuple(ENTITY_WRITERS) + tuple(SCHEMA_WRITERS)
CHECK_PACK_FORMATS = ("sqlite", "postgres")   # these also get output/data/<fmt>/<schema_id>.checks.sql


def write_entity(fmt: str, path: Path, entity: Mapping[str, Any],
                 rows: Iterable[Mapping[str, Any]]) -> FileInfo:
    try:
        writer = ENTITY_WRITERS[fmt]
    except KeyError:
        raise ValueError(f"unknown per-entity format {fmt!r}; supported: {sorted(ENTITY_WRITERS)}") from None
    return writer(Path(path), entity, rows)


__all__ = ["FileInfo", "write_entity", "write_sql", "write_sqlite", "write_postgres", "write_sql_checks", "run_sqlite_checks", "entity_order", "sha256_file",
           "ENTITY_WRITERS", "SCHEMA_WRITERS", "CHECK_PACK_FORMATS", "EXTENSIONS", "SUPPORTED_FORMATS"]

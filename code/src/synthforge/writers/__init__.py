"""Writers (module 3, Output and runner).

Per-entity formats: write_entity(fmt, path, entity, rows) -> FileInfo
All-entities formats (SQL INSERT): write_sql(path, schema, rows_for) -> FileInfo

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
from .text_formats import write_csv, write_json, write_jsonl

EntityWriter = Callable[[Path, Mapping[str, Any], Iterable[Mapping[str, Any]]], FileInfo]

ENTITY_WRITERS: dict[str, EntityWriter] = {
    "csv": write_csv,
    "json": write_json,
    "jsonl": write_jsonl,
}
EXTENSIONS = {"csv": "csv", "json": "json", "jsonl": "jsonl", "sql": "sql"}
SCHEMA_WRITERS = {"sql": write_sql}
SUPPORTED_FORMATS = tuple(ENTITY_WRITERS) + tuple(SCHEMA_WRITERS)


def write_entity(fmt: str, path: Path, entity: Mapping[str, Any],
                 rows: Iterable[Mapping[str, Any]]) -> FileInfo:
    try:
        writer = ENTITY_WRITERS[fmt]
    except KeyError:
        raise ValueError(f"unknown per-entity format {fmt!r}; supported: {sorted(ENTITY_WRITERS)}") from None
    return writer(Path(path), entity, rows)


__all__ = ["FileInfo", "write_entity", "write_sql", "entity_order", "sha256_file",
           "ENTITY_WRITERS", "SCHEMA_WRITERS", "EXTENSIONS", "SUPPORTED_FORMATS"]

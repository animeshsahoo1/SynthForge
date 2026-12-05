"""Schema import: turn a user's schema file into the canonical ``Schema`` model."""

from __future__ import annotations

from pathlib import Path
from typing import Union

from .canonical import SchemaImportError, detect_format, load_canonical, read_source
from .result import ImportReport, ImportResult
from .sql_ddl import import_sql


def import_schema(source: Union[str, bytes, Path]) -> ImportResult:
    """Import a schema from a file path, bytes or text, detecting canonical JSON or SQL DDL."""
    is_path = isinstance(source, Path) or (
        isinstance(source, str) and "\n" not in source and len(source) < 260 and Path(source).is_file())
    path = Path(source) if is_path else None
    text = read_source(path if path else source)
    if path and path.suffix.lower() == ".sql":
        return import_sql(text, schema_id=path.stem)
    if path and path.suffix.lower() == ".json":
        return ImportResult(load_canonical(text))
    if detect_format(text) == "sql_ddl":
        return import_sql(text)
    return ImportResult(load_canonical(text))


__all__ = ["ImportReport", "ImportResult", "SchemaImportError", "detect_format", "import_schema",
           "import_sql", "load_canonical"]

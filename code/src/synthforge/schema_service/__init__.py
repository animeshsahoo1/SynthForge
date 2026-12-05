"""Schema import: turn a user's schema file into the canonical ``Schema`` model.

Formats: canonical JSON, SQL DDL, JSON Schema, OpenAPI 3 (YAML or JSON), CSV data dictionary and CSV template.
"""

from __future__ import annotations

from pathlib import Path
from typing import Optional, Union

from .canonical import SchemaImportError, detect_format, load_canonical, read_source
from .csv_import import import_csv
from .json_schema import import_json_schema
from .openapi import import_openapi
from .result import ImportReport, ImportResult
from .sql_ddl import import_sql


def import_schema(source: Union[str, bytes, Path], schema_id: Optional[str] = None,
                  entity_name: Optional[str] = None) -> ImportResult:
    """Import a schema from a file path, bytes or text; the format is detected from the content.

    ``schema_id`` and ``entity_name`` name the result when the format has no name of its own (SQL, JSON Schema,
    CSV). A file name is used when they are not given.
    """
    is_path = isinstance(source, Path) or (
        isinstance(source, str) and "\n" not in source and len(source) < 260 and Path(source).is_file())
    path = Path(source) if is_path else None
    text = read_source(path if path else source)
    stem = path.name.split(".")[0] if path else None
    kind = "sql_ddl" if path and path.suffix.lower() == ".sql" else detect_format(text)
    if kind == "sql_ddl":
        return import_sql(text, schema_id=schema_id or stem or "imported_sql")
    if kind == "json_schema":
        return import_json_schema(text, schema_id, entity_name)
    if kind == "openapi":
        return import_openapi(text, schema_id)
    if kind in ("csv_dictionary", "csv_template"):
        return import_csv(text, entity_name, schema_id, stem or "records")
    return ImportResult(load_canonical(text))


__all__ = ["ImportReport", "ImportResult", "SchemaImportError", "detect_format", "import_csv", "import_json_schema",
           "import_openapi", "import_schema", "import_sql", "load_canonical"]

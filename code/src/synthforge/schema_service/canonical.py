"""Import a canonical JSON schema into the typed ``Schema`` model."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Union

from pydantic import ValidationError

from synthforge.model import Schema


class SchemaImportError(ValueError):
    """The schema could not be imported. ``problems`` lists ``path: message`` lines."""

    def __init__(self, problems: list[str]):
        self.problems = problems
        super().__init__("; ".join(problems))


MAX_BYTES = 5_000_000  # a schema file larger than this is not a schema (and may hold data)


def read_source(source: Union[str, bytes, Path]) -> str:
    """Text of a schema given as a path, bytes or text. Refuses empty, oversized or non-UTF-8 input."""
    if isinstance(source, Path):
        try:
            raw = source.read_bytes()
        except OSError as exc:
            raise SchemaImportError([f"(file) cannot read {source.name}: {exc.strerror}"]) from exc
    elif isinstance(source, bytes):
        raw = source
    else:
        raw = str(source).encode("utf-8")
    if len(raw) > MAX_BYTES:
        raise SchemaImportError([f"(file) {len(raw):,} bytes is over the {MAX_BYTES:,} byte limit for a schema"])
    try:
        text = raw.decode("utf-8-sig")  # also drops a byte-order mark
    except UnicodeDecodeError as exc:
        raise SchemaImportError([f"(file) not UTF-8 text (byte {exc.start})"]) from exc
    if not text.strip():
        raise SchemaImportError(["(file) the schema is empty"])
    return text


def _path(loc: tuple) -> str:
    """('entities', 2, 'fields', 1, 'min') -> 'entities[2].fields[1].min'"""
    out = ""
    for part in loc:
        out += f"[{part}]" if isinstance(part, int) else (f".{part}" if out else str(part))
    return out or "(schema)"


def detect_format(text: str) -> str:
    """Guess the format of schema text: ``canonical_json`` or ``sql_ddl``."""
    head = text.lstrip("\ufeff \t\r\n")
    if head.startswith("{"):
        return "canonical_json"
    if "create table" in text.lower():
        return "sql_ddl"
    raise SchemaImportError(["(schema): not canonical JSON and no CREATE TABLE found"])


def load_canonical(source: Union[str, bytes, Path, dict[str, Any]]) -> Schema:
    """Load a canonical schema from a dict, JSON text or a file path.

    Raises ``SchemaImportError`` with one ``path: message`` line per problem.
    """
    if isinstance(source, dict):
        data = source
    else:
        try:
            data = json.loads(read_source(source))
        except json.JSONDecodeError as exc:
            raise SchemaImportError([f"(json) line {exc.lineno}: {exc.msg}"]) from exc
        if not isinstance(data, dict):
            raise SchemaImportError([f"(json) a schema is an object, found {type(data).__name__}"])
    try:
        return Schema.model_validate(data)
    except ValidationError as exc:
        raise SchemaImportError([f"{_path(e['loc'])}: {e['msg']}" for e in exc.errors()]) from exc

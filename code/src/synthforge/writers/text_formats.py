"""CSV, JSON (array) and JSON Lines writers. One file per entity, rows streamed."""

from __future__ import annotations

import csv
from pathlib import Path
from typing import Any, Iterable, Mapping

from .base import FileInfo, HashingSink
from .columns import MISSING, FlatLayout
from .render import array_text, is_meta_key, scalar_text, to_json


def _ordered_row(row: Mapping[str, Any], field_order: list[str]) -> dict[str, Any]:
    """Schema field order first, then any extra keys in their row order; meta keys dropped.

    Absent keys stay absent (MISSING_FIELD), None stays null.
    """
    out = {name: row[name] for name in field_order if name in row}
    for key, value in row.items():
        if key not in out and not is_meta_key(key):
            out[key] = value
    return out


def write_csv(path: Path, entity: Mapping[str, Any], rows: Iterable[Mapping[str, Any]]) -> FileInfo:
    layout = FlatLayout(entity)
    unknown: set[str] = set()
    records = 0
    with HashingSink(path) as sink:
        writer = csv.writer(sink, lineterminator="\n", quoting=csv.QUOTE_MINIMAL)
        writer.writerow(layout.names)
        for row in rows:
            cells = []
            for col, value in zip(layout.columns, layout.values(row)):
                if value is MISSING or value is None:
                    cells.append("")          # missing and null both become an empty cell (FAQ Q22)
                elif isinstance(value, (list, tuple)):
                    cells.append(array_text(value, col.array_delimiter))
                else:
                    cells.append(scalar_text(value))
            writer.writerow(cells)
            unknown.update(layout.unknown_keys(row))
            records += 1
        digest = sink.close()
    return FileInfo(path=str(path), format="csv", entity=entity["name"], records=records,
                    bytes=sink.bytes, sha256=digest, unknown_keys=sorted(unknown))


def write_json(path: Path, entity: Mapping[str, Any], rows: Iterable[Mapping[str, Any]]) -> FileInfo:
    """A JSON array, 2-space indent, like the organisers' sample packs. Streams row by row."""
    order = [f["name"] for f in entity.get("fields", [])]
    records = 0
    with HashingSink(path) as sink:
        for row in rows:
            body = to_json(_ordered_row(row, order), indent=2)
            sink.write(("[\n  " if records == 0 else ",\n  ") + body.replace("\n", "\n  "))
            records += 1
        sink.write("[]\n" if records == 0 else "\n]\n")
        digest = sink.close()
    return FileInfo(path=str(path), format="json", entity=entity["name"], records=records,
                    bytes=sink.bytes, sha256=digest)


def write_jsonl(path: Path, entity: Mapping[str, Any], rows: Iterable[Mapping[str, Any]]) -> FileInfo:
    order = [f["name"] for f in entity.get("fields", [])]
    records = 0
    with HashingSink(path) as sink:
        for row in rows:
            sink.write(to_json(_ordered_row(row, order)) + "\n")
            records += 1
        digest = sink.close()
    return FileInfo(path=str(path), format="jsonl", entity=entity["name"], records=records,
                    bytes=sink.bytes, sha256=digest)

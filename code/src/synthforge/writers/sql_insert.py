"""SQL INSERT writer: one file for all entities, parents first, so it loads with
foreign keys switched on (organisers' convention).

Values are written as literals without any type repair: a deliberately broken value
such as 'abc' in an integer column is written as the string 'abc'. Loading such rows
into strictly typed tables fails on purpose; that is the defect being tested.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from graphlib import CycleError, TopologicalSorter
from pathlib import Path
from typing import Any, Callable, Iterable, Mapping

from .base import FileInfo, HashingSink
from .columns import MISSING, FlatLayout
from .render import array_text, scalar_text


def entity_order(schema: Mapping[str, Any]) -> list[str]:
    """Entity names with every parent before its children; schema order breaks ties.

    Self-references are ignored. A cycle between tables falls back to schema order.
    """
    names = [e["name"] for e in schema.get("entities", [])]
    position = {n: i for i, n in enumerate(names)}
    graph: dict[str, set[str]] = {n: set() for n in names}
    for rel in schema.get("relationships", []):
        parent, child = rel.get("parent"), rel.get("child")
        if parent in graph and child in graph and parent != child:
            graph[child].add(parent)
    sorter = TopologicalSorter(graph)
    try:
        sorter.prepare()
    except CycleError:
        return names
    order: list[str] = []
    while sorter.is_active():
        ready = sorted(sorter.get_ready(), key=position.__getitem__)
        order.extend(ready)
        sorter.done(*ready)
    return order


def quote_ident(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


def sql_literal(value: Any, array_delimiter: str = "|") -> str:
    if value is None or value is MISSING:
        return "NULL"
    if isinstance(value, bool):
        return "TRUE" if value else "FALSE"
    if isinstance(value, int):
        return str(value)
    if isinstance(value, Decimal) and value.is_finite():
        return scalar_text(value)
    if isinstance(value, float) and value == value and abs(value) != float("inf"):
        return repr(value)
    if isinstance(value, (list, tuple)):
        text = array_text(value, array_delimiter)
    elif isinstance(value, date):
        text = scalar_text(value)
    else:
        text = scalar_text(value)
    return "'" + text.replace("'", "''") + "'"


def write_sql(path: Path, schema: Mapping[str, Any],
              rows_for: Callable[[str], Iterable[Mapping[str, Any]]] | Mapping[str, Iterable[Mapping[str, Any]]],
              ) -> FileInfo:
    """Write INSERT statements for every entity in parent-first order.

    `rows_for` is either a mapping entity -> rows or a function returning an iterable of
    rows for an entity name; it is called in parent-first order, so a runner can stream.
    """
    get_rows = rows_for if callable(rows_for) else (lambda name: rows_for.get(name, ()))
    entities = {e["name"]: e for e in schema.get("entities", [])}
    records = 0
    with HashingSink(path) as sink:
        sink.write(f"-- {schema.get('schema_id', 'schema')} {schema.get('schema_version', '')}".rstrip()
                   + ": fictional synthetic data, parents first\n")
        for name in entity_order(schema):
            layout = FlatLayout(entities[name])
            table = quote_ident(name)
            cols = ", ".join(quote_ident(c) for c in layout.names)
            for row in get_rows(name):
                values = ", ".join(sql_literal(v, c.array_delimiter)
                                   for c, v in zip(layout.columns, layout.values(row)))
                sink.write(f"INSERT INTO {table} ({cols}) VALUES ({values});\n")
                records += 1
        digest = sink.close()
    return FileInfo(path=str(path), format="sql", entity=None, records=records,
                    bytes=sink.bytes, sha256=digest)

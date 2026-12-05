"""SQL INSERT writer: one file for all entities, parents first, so it loads with
foreign keys switched on (organisers' convention).

Values are written as literals without any type repair: a deliberately broken value
such as 'abc' in an integer column is written as the string 'abc'. Loading such rows
into strictly typed tables fails on purpose; that is the defect being tested.
"""

from __future__ import annotations

import heapq
import re
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Any, Callable, Iterable, Mapping

from .base import FileInfo, HashingSink, Spool
from .columns import MISSING, FlatLayout
from .render import array_text, scalar_text


def entity_order(schema: Mapping[str, Any]) -> list[str]:
    """Entity names with every parent before its children, otherwise in schema order: at each step
    the earliest ready entity in the schema comes next, so a schema already listed parents-first keeps
    its order (as in the organisers' samples). Self-references are ignored; a cycle falls back to
    schema order."""
    names = [e["name"] for e in schema.get("entities", [])]
    position = {n: i for i, n in enumerate(names)}
    parents: dict[str, set[str]] = {n: set() for n in names}
    for rel in schema.get("relationships", []):
        parent, child = rel.get("parent"), rel.get("child")
        if parent in parents and child in parents and parent != child:
            parents[child].add(parent)
    children: dict[str, list[str]] = {n: [] for n in names}
    for child, ps in parents.items():
        for p in ps:
            children[p].append(child)
    waiting = {n: len(ps) for n, ps in parents.items()}
    ready = [position[n] for n in names if waiting[n] == 0]
    heapq.heapify(ready)
    order: list[str] = []
    while ready:
        name = names[heapq.heappop(ready)]
        order.append(name)
        for child in children[name]:
            waiting[child] -= 1
            if waiting[child] == 0:
                heapq.heappush(ready, position[child])
    return order if len(order) == len(names) else names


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


SQL_RESERVED = frozenset("""
all and any as asc between by case check column constraint create cross current date default delete desc
distinct drop else end exists false fetch for foreign from full grant group having in index inner insert
intersect into is join key left like limit natural not null offset on or order outer primary references
right row rows select set table then time timestamp to true union unique update user using values when
where window with""".split())
_BARE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


def sql_ident(name: str) -> str:
    """Bare like the organisers' samples (customer_id), quoted only when it has to be
    (dotted nested columns, spaces, reserved words such as "order")."""
    return name if _BARE.match(name) and name.lower() not in SQL_RESERVED else quote_ident(name)


def write_sql(path: Path, schema: Mapping[str, Any],
              rows_for: Callable[[str], Iterable[Mapping[str, Any]]] | Mapping[str, Iterable[Mapping[str, Any]]],
              ) -> FileInfo:
    """One INSERT file for all entities in parent-first order, laid out like the organisers' P01:

      -- INSERT statements for schema <schema_id> <version>
      -- Parent tables first so the file loads with foreign keys enabled.

      -- <entity>: <n> rows
      INSERT INTO ...;

    `rows_for` is a mapping entity -> rows or a function returning rows for an entity name; it is called
    in parent-first order, so a runner can stream. Each table is spooled to a temporary file first,
    because its row count comes before its rows.
    """
    path = Path(path)
    get_rows = rows_for if callable(rows_for) else (lambda name: rows_for.get(name, ()))
    entities = {e["name"]: e for e in schema.get("entities", [])}
    records = 0
    spools: list[tuple[str, Spool]] = []
    try:
        for name in entity_order(schema):
            layout = FlatLayout(entities[name])
            table = sql_ident(name)
            cols = ", ".join(sql_ident(c) for c in layout.names)
            spool = Spool(path, str(len(spools)))
            spools.append((name, spool))
            for row in get_rows(name):
                values = ", ".join(sql_literal(v, c.array_delimiter)
                                   for c, v in zip(layout.columns, layout.values(row)))
                spool.write(f"INSERT INTO {table} ({cols}) VALUES ({values});\n")
                spool.count += 1
            records += spool.count
        with HashingSink(path) as sink:
            title = f"{schema.get('schema_id', 'schema')} {schema.get('schema_version', '')}".rstrip()
            sink.write(f"-- INSERT statements for schema {title}\n"
                       "-- Parent tables first so the file loads with foreign keys enabled.\n")
            for name, spool in spools:
                sink.write(f"\n-- {name}: {spool.count} rows\n")
                spool.copy_into(sink)
            digest = sink.close()
    finally:
        for _, spool in spools:
            spool.discard()
    return FileInfo(path=str(path), format="sql_insert", entity="all", records=records,
                    bytes=sink.bytes, sha256=digest)

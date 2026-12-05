"""Output as real database tables (problem setter: "output into real tables").

  write_sqlite(path, schema, rows_for)   -> a SQLite database file, loaded and ready to query
  write_postgres(path, schema, rows_for) -> a PostgreSQL script: CREATE TABLE, INSERT, foreign keys

Both build the tables from the canonical schema: one column per flat column (nested objects become
dotted columns, arrays one text column), the primary key, NOT NULL for required fields, UNIQUE for
`unique` fields, and a foreign key for every relationship.

How planted defects meet the database (the same in both):
  * primary key, UNIQUE and NOT NULL are enforced when a row is inserted, so a duplicate key or a
    missing required value is refused by the database, exactly as a real load would refuse it.
    SQLite records each refused row in `_synthforge_rejected_rows` (entity, row number, reason,
    the row as JSON); nothing is dropped silently. In PostgreSQL each INSERT is its own statement,
    so a refused row fails alone and the rest of the script still runs.
  * foreign keys are declared but checked after loading, so orphan rows stay in the table and can
    be found (SQLite: `PRAGMA foreign_key_check`; PostgreSQL: constraints added `NOT VALID`).
  * column types: SQLite accepts any value in any column (no STRICT tables), so a bad value such as
    'abc' in an integer column is kept. PostgreSQL types are strict, so it refuses such a row.
    SQLite decimals are stored as exact text with their scale; an integer beyond 64 bits becomes an
    approximate REAL in SQLite (its integer columns cannot hold it).

Values are never repaired. Output is deterministic: the same rows give the same bytes.
"""

from __future__ import annotations

import os
import sqlite3
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any, Callable, Iterable, Mapping

from .base import FileInfo, HashingSink, sha256_file
from .columns import MISSING, Column, FlatLayout
from .render import array_text, scalar_text, to_json
from .sql_insert import entity_order, quote_ident, sql_literal

REJECTED_TABLE = "_synthforge_rejected_rows"
PG_MAX_IDENT_BYTES = 63

RowsFor = Callable[[str], Iterable[Mapping[str, Any]]] | Mapping[str, Iterable[Mapping[str, Any]]]


# --------------------------------------------------------------------------------------------
# Table definitions from the schema
# --------------------------------------------------------------------------------------------

@dataclass
class ColumnSpec:
    column: Column
    field: Mapping[str, Any]
    not_null: bool


@dataclass
class ForeignKey:
    name: str
    columns: list[str]
    parent: str
    parent_columns: list[str]


@dataclass
class TableSpec:
    name: str
    layout: FlatLayout
    columns: list[ColumnSpec]
    primary_key: list[str]
    uniques: list[list[str]] = field(default_factory=list)
    foreign_keys: list[ForeignKey] = field(default_factory=list)


def _leaf_fields(fields: list[Mapping[str, Any]], required_chain: bool = True):
    """(field, all ancestors and itself required) for every flat column, in column order."""
    for f in fields:
        req = required_chain and bool(f.get("required"))
        if f.get("type") == "object" and f.get("fields"):
            yield from _leaf_fields(f["fields"], req)
        else:
            yield f, req


def table_specs(schema: Mapping[str, Any]) -> tuple[list[TableSpec], list[str]]:
    """Table definitions in parent-first order, and notes about anything that could not be built."""
    notes: list[str] = []
    entities = {e["name"]: e for e in schema.get("entities", [])}
    specs: dict[str, TableSpec] = {}
    for name in entity_order(schema):
        entity = entities[name]
        layout = FlatLayout(entity)
        cols = [ColumnSpec(c, f, req) for c, (f, req) in zip(layout.columns, _leaf_fields(entity.get("fields", [])))]
        names = set(layout.names)
        pk = list(entity.get("primary_key") or [])
        if any(k not in names for k in pk):
            notes.append(f"{name}: primary key {pk} names a column that is not in the table; no primary key made")
            pk = []
        for c in cols:                       # primary key columns are NOT NULL in every database
            if c.column.name in pk:
                c.not_null = True
        uniques = [[c.column.name] for c in cols if c.field.get("unique") and [c.column.name] != pk]
        specs[name] = TableSpec(name, layout, cols, pk, uniques)

    for i, rel in enumerate(schema.get("relationships", []), start=1):
        parent, child = rel.get("parent"), rel.get("child")
        pkeys, ckeys = list(rel.get("parent_key") or []), list(rel.get("child_key") or [])
        rid = rel.get("relationship_id") or f"REL{i}"
        if parent not in specs or child not in specs:
            notes.append(f"{rid}: entity {parent if parent not in specs else child!r} not found; no foreign key made")
            continue
        if not pkeys or len(pkeys) != len(ckeys):
            notes.append(f"{rid}: parent_key and child_key must be non-empty and the same length; no foreign key made")
            continue
        missing = [k for k in pkeys if k not in specs[parent].layout.names] + \
                  [k for k in ckeys if k not in specs[child].layout.names]
        if missing:
            notes.append(f"{rid}: column(s) {missing} not found; no foreign key made")
            continue
        p = specs[parent]
        if pkeys != p.primary_key and pkeys not in p.uniques:
            p.uniques.append(pkeys)          # a foreign key must point at a unique column set
        specs[child].foreign_keys.append(ForeignKey(f"fk_{rid}", ckeys, parent, pkeys))
    return list(specs.values()), notes


def column_type(spec: ColumnSpec, dialect: str) -> str:
    f, t = spec.field, spec.field.get("type", "string")
    if dialect == "sqlite":
        # decimals stay exact fixed-scale text ('9.90'); SQLite still computes with them (sum, <, ...)
        return {"integer": "INTEGER", "boolean": "BOOLEAN"}.get(t, "TEXT")
    if t == "integer":
        return "BIGINT"
    if t == "decimal":
        scale = f.get("scale")
        return f"NUMERIC(38, {int(scale)})" if isinstance(scale, int) and 0 <= scale <= 38 else "NUMERIC"
    if t == "boolean":
        return "BOOLEAN"
    if t == "date":
        return "DATE"
    if t == "timestamp":
        return "TIMESTAMPTZ"
    if t == "uuid":
        return "UUID"
    max_len = f.get("max_length")
    if t in ("string", "email", "url", "category", "text") and isinstance(max_len, int) and max_len > 0 \
            and not isinstance(max_len, bool):
        return f"VARCHAR({max_len})"
    return "TEXT"


def _cols(names: list[str]) -> str:
    return ", ".join(quote_ident(n) for n in names)


def create_table_sql(spec: TableSpec, dialect: str, inline_foreign_keys: bool) -> str:
    lines = [f"  {quote_ident(c.column.name)} {column_type(c, dialect)}" + (" NOT NULL" if c.not_null else "")
             for c in spec.columns]
    if spec.primary_key:
        lines.append(f"  PRIMARY KEY ({_cols(spec.primary_key)})")
    for u in spec.uniques:
        lines.append(f"  UNIQUE ({_cols(u)})")
    if inline_foreign_keys:
        for fk in spec.foreign_keys:
            lines.append(f"  CONSTRAINT {quote_ident(fk.name)} FOREIGN KEY ({_cols(fk.columns)}) "
                         f"REFERENCES {quote_ident(fk.parent)} ({_cols(fk.parent_columns)})")
    return f"CREATE TABLE {quote_ident(spec.name)} (\n" + ",\n".join(lines) + "\n)"


def _getter(rows_for: RowsFor) -> Callable[[str], Iterable[Mapping[str, Any]]]:
    return rows_for if callable(rows_for) else (lambda name: rows_for.get(name, ()))


# --------------------------------------------------------------------------------------------
# SQLite
# --------------------------------------------------------------------------------------------

def sqlite_value(value: Any, delimiter: str = "|") -> Any:
    """A value SQLite can store, without repairing it."""
    if value is None or value is MISSING:
        return None
    if isinstance(value, bool):
        return 1 if value else 0
    if isinstance(value, int):
        return value if -(1 << 63) <= value < (1 << 63) else str(value)
    if isinstance(value, float):
        return value if value == value and abs(value) != float("inf") else repr(value)
    if isinstance(value, str):
        return value
    if isinstance(value, Decimal):
        return scalar_text(value)
    if isinstance(value, (datetime, date)):
        return scalar_text(value)
    if isinstance(value, (list, tuple)):
        return array_text(value, delimiter)
    if isinstance(value, (bytes, bytearray)):
        return bytes(value)
    return scalar_text(value)


def _row_json(row: Mapping[str, Any]) -> str:
    return to_json({k: v for k, v in row.items() if not str(k).startswith("_")})


def write_sqlite(path: Path, schema: Mapping[str, Any], rows_for: RowsFor) -> FileInfo:
    """Build and load a SQLite database. Refused rows go to `_synthforge_rejected_rows`.

    FileInfo extras: `load` = {entity: {"inserted", "rejected"}}, `foreign_key_violations` =
    {constraint: orphan rows}, `notes` (anything in the schema that could not become a constraint).
    """
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    if tmp.exists():
        tmp.unlink()
    specs, notes = table_specs(schema)
    if any(s.name == REJECTED_TABLE for s in specs):
        raise ValueError(f"entity name {REJECTED_TABLE!r} is reserved")
    get_rows = _getter(rows_for)
    load: dict[str, dict[str, int]] = {}
    fk_violations: dict[str, int] = {}
    con = sqlite3.connect(tmp, isolation_level=None)
    try:
        con.execute("PRAGMA page_size = 4096")
        con.execute("PRAGMA journal_mode = OFF")
        con.execute("PRAGMA synchronous = OFF")
        con.execute("PRAGMA foreign_keys = OFF")   # declared, checked after loading
        con.execute("BEGIN")
        for spec in specs:
            con.execute(create_table_sql(spec, "sqlite", inline_foreign_keys=True))
        con.execute(f"CREATE TABLE {quote_ident(REJECTED_TABLE)} (\n  entity TEXT NOT NULL,\n"
                    "  row_number INTEGER NOT NULL,\n  reason TEXT NOT NULL,\n  row_json TEXT NOT NULL\n)")
        reject_sql = f"INSERT INTO {quote_ident(REJECTED_TABLE)} VALUES (?, ?, ?, ?)"
        for spec in specs:
            sql = (f"INSERT INTO {quote_ident(spec.name)} ({_cols(spec.layout.names)}) "
                   f"VALUES ({', '.join('?' * len(spec.columns))})")
            delims = [c.column.array_delimiter for c in spec.columns]
            inserted = rejected = 0
            for n, row in enumerate(get_rows(spec.name), start=1):
                values = [sqlite_value(v, d) for v, d in zip(spec.layout.values(row), delims)]
                try:
                    con.execute(sql, values)
                    inserted += 1
                except sqlite3.IntegrityError as exc:
                    con.execute(reject_sql, (spec.name, n, str(exc), _row_json(row)))
                    rejected += 1
            load[spec.name] = {"inserted": inserted, "rejected": rejected}
        con.execute("COMMIT")
        # foreign_key_check rows are (table, rowid, parent, fk id); map ids back to constraint names
        for spec in specs:
            if not spec.foreign_keys:
                continue
            for fk in spec.foreign_keys:
                fk_violations[fk.name] = 0
            id_to_fk = _match_fk_ids(spec, con)
            for row in con.execute(f"PRAGMA foreign_key_check({quote_ident(spec.name)})"):
                if row[3] in id_to_fk:
                    fk_violations[id_to_fk[row[3]]] += 1
        con.execute("VACUUM")
    finally:
        con.close()
    os.replace(tmp, path)
    info = FileInfo(path=str(path), format="sqlite", entity=None,
                    records=sum(v["inserted"] for v in load.values()),
                    bytes=path.stat().st_size, sha256=sha256_file(path))
    info["load"] = load
    info["foreign_key_violations"] = fk_violations
    if notes:
        info["notes"] = notes
    return info


def _match_fk_ids(spec: TableSpec, con: sqlite3.Connection) -> dict[int, str]:
    """SQLite numbers foreign keys by id (in reverse order of declaration); map ids to our names."""
    by_id: dict[int, list[tuple[int, str, str, str]]] = {}
    for fid, seq, parent, frm, to, *_ in con.execute(f"PRAGMA foreign_key_list({quote_ident(spec.name)})"):
        by_id.setdefault(fid, []).append((seq, parent, frm, to))
    out: dict[int, str] = {}
    for fid, parts in by_id.items():
        parts.sort()
        key = (parts[0][1], [p[2] for p in parts], [p[3] for p in parts])
        for fk in spec.foreign_keys:
            if (fk.parent, fk.columns, fk.parent_columns) == key and fk.name not in out.values():
                out[fid] = fk.name
                break
    return out


# --------------------------------------------------------------------------------------------
# PostgreSQL
# --------------------------------------------------------------------------------------------

def write_postgres(path: Path, schema: Mapping[str, Any], rows_for: RowsFor) -> FileInfo:
    """A PostgreSQL script: drop and create the tables, insert every row, add the foreign keys.

    Run with `psql -f <file>`; do not wrap it in one transaction, so a refused row fails alone.
    Foreign keys are added `NOT VALID` after the rows, so orphan rows stay and can be listed.
    """
    path = Path(path)
    specs, notes = table_specs(schema)
    get_rows = _getter(rows_for)
    for spec in specs:
        idents = [spec.name, *spec.layout.names, *(fk.name for fk in spec.foreign_keys)]
        notes.extend(f"{spec.name}: name {n!r} is longer than PostgreSQL's 63-byte limit and will be shortened"
                     for n in idents if len(n.encode("utf-8")) > PG_MAX_IDENT_BYTES)
    sid = schema.get("schema_id", "schema")
    records = 0
    with HashingSink(path) as sink:
        sink.write(f"-- {sid} {schema.get('schema_version', '')}".rstrip()
                   + ": fictional synthetic data for PostgreSQL\n")
        sink.write("-- Run with: psql -d <database> -f <this file>   (not in one transaction)\n"
                   "-- Rows carrying planted key, null, length or type defects are refused one by one.\n"
                   "-- Foreign keys are added NOT VALID at the end, so orphan rows stay for checking.\n")
        for note in notes:
            sink.write(f"-- NOTE: {note}\n")
        sink.write("\nSET client_encoding = 'UTF8';\nSET standard_conforming_strings = on;\n"
                   "SET client_min_messages = warning;\n\n")
        for spec in reversed(specs):
            sink.write(f"DROP TABLE IF EXISTS {quote_ident(spec.name)} CASCADE;\n")
        sink.write("\n")
        for spec in specs:
            sink.write(create_table_sql(spec, "postgres", inline_foreign_keys=False) + ";\n\n")
        for spec in specs:
            table, cols = quote_ident(spec.name), _cols(spec.layout.names)
            delims = [c.column.array_delimiter for c in spec.columns]
            for row in get_rows(spec.name):
                values = ", ".join(_pg_literal(v, d) for v, d in zip(spec.layout.values(row), delims))
                sink.write(f"INSERT INTO {table} ({cols}) VALUES ({values});\n")
                records += 1
        fks = [(s, fk) for s in specs for fk in s.foreign_keys]
        if fks:
            sink.write("\n")
        for spec, fk in fks:
            sink.write(f"ALTER TABLE {quote_ident(spec.name)} ADD CONSTRAINT {quote_ident(fk.name)} "
                       f"FOREIGN KEY ({_cols(fk.columns)}) REFERENCES {quote_ident(fk.parent)} "
                       f"({_cols(fk.parent_columns)}) NOT VALID;\n")
        digest = sink.close()
    info = FileInfo(path=str(path), format="postgres", entity=None, records=records,
                    bytes=sink.bytes, sha256=digest)
    if notes:
        info["notes"] = notes
    return info


def _pg_literal(value: Any, delimiter: str) -> str:
    if isinstance(value, str) and "\x00" in value:
        value = value.replace("\x00", "\\0")   # PostgreSQL text cannot hold NUL; keep it visible
    if isinstance(value, float) and (value != value or abs(value) == float("inf")):
        return "'" + repr(value) + "'"
    return sql_literal(value, delimiter)

"""SQL check pack: queries, built from the schema, that count rule-breaking rows in the loaded tables.

  sql_checks(schema, dialect)              -> list[Check]
  write_sql_checks(path, schema, dialect)  -> FileInfo   (one SELECT per check)
  run_sqlite_checks(db_path, schema)       -> list[dict] (runs the SQLite pack, for tests and tools)

Every query returns one row: check_id, entity, check_name, column_name, violations.
`violations` is the number of offending rows (for duplicates: the extra copies), so a clean dataset
gives 0 everywhere. Run it after loading the tables written by `writers.tables`:

  sqlite3 -header -column output/data/sqlite/<schema>.sqlite < output/data/sqlite/<schema>.checks.sql
  psql -d <database> -f output/data/postgres/<schema>.checks.sql

Checks: primary key (null, duplicate), required (null), unique (duplicate), foreign key (orphan),
enum, min, max, min_length, max_length, type (SQLite only, where PostgreSQL refuses at insert),
pattern (PostgreSQL only, as SQLite has no regular expressions), refused at load (SQLite only).
These are a tester's audit queries, not the validator (module 4), which reads the files.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Mapping

from .base import FileInfo, HashingSink
from .sql_insert import quote_ident
from .tables import REJECTED_TABLE, ColumnSpec, TableSpec, table_specs

NUMERIC = ("integer", "decimal")
TEXTUAL = ("string", "email", "url", "category", "text", "uuid")
_DATE_GLOB = "[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]*"


@dataclass(frozen=True)
class Check:
    check_id: str
    entity: str
    check_name: str
    column_name: str
    sql: str          # a query returning one number: the violations


def _lit(text: Any) -> str:
    return "'" + str(text).replace("'", "''") + "'"


def _num(value: Any) -> str | None:
    if isinstance(value, bool) or not isinstance(value, (int, float, str)):
        return None
    try:
        float(value)
    except ValueError:
        return None
    return str(value)


def _is_number_sqlite(col: str) -> str:
    """SQLite: the value is a number, or text that reads as one (decimals are stored as text)."""
    return (f"(typeof({col}) IN ('integer', 'real') OR (typeof({col}) = 'text' AND {col} <> '' "
            f"AND {col} NOT GLOB '*[^0-9.eE+-]*' AND {col} GLOB '*[0-9]*'))")


def _column_checks(t: TableSpec, c: ColumnSpec, dialect: str) -> list[tuple[str, str, str]]:
    """(check_name, column, where) for one column; where selects the offending rows."""
    f, name = c.field, c.column.name
    col, typ = quote_ident(name), f.get("type", "string")
    out: list[tuple[str, str, str]] = []
    if c.not_null and name not in t.primary_key:
        out.append(("required_null", name, f"{col} IS NULL"))
    if typ == "array" or (typ == "object" and not f.get("fields")):
        return out
    sqlite = dialect == "sqlite"
    if sqlite and typ == "integer":
        out.append(("type", name, f"{col} IS NOT NULL AND typeof({col}) <> 'integer'"))
    elif sqlite and typ == "decimal":
        out.append(("type", name, f"{col} IS NOT NULL AND NOT {_is_number_sqlite(col)}"))
    elif sqlite and typ == "boolean":
        out.append(("type", name, f"{col} IS NOT NULL AND {col} NOT IN (0, 1)"))
    elif sqlite and typ in ("date", "timestamp"):
        out.append(("type", name, f"{col} IS NOT NULL AND {col} NOT GLOB '{_DATE_GLOB}'"))

    enum = f.get("enum")
    if isinstance(enum, list) and enum and typ not in ("boolean",):
        values = ", ".join(_lit(v) if not isinstance(v, (int, float)) or isinstance(v, bool) else str(v)
                           for v in enum)
        cast = f"CAST({col} AS TEXT)" if dialect == "postgres" and typ not in TEXTUAL else col
        out.append(("enum", name, f"{col} IS NOT NULL AND {cast} NOT IN ({values})"))

    for bound, op in (("min", "<"), ("max", ">")):
        if bound not in f:
            continue
        if typ in NUMERIC and (v := _num(f[bound])) is not None:
            if sqlite:
                out.append((bound, name, f"{col} IS NOT NULL AND {_is_number_sqlite(col)} "
                                         f"AND CAST({col} AS REAL) {op} {v}"))
            else:
                out.append((bound, name, f"{col} {op} {v}"))
        elif typ in ("date", "timestamp") and isinstance(f[bound], str):
            if sqlite:   # ISO text compares in time order once it looks like a date
                out.append((bound, name, f"{col} GLOB '{_DATE_GLOB}' AND {col} {op} {_lit(f[bound])}"))
            else:
                out.append((bound, name, f"{col} {op} {_lit(f[bound])}"))

    if typ in TEXTUAL:
        for bound, op in (("min_length", "<"), ("max_length", ">")):
            n = f.get(bound)
            if isinstance(n, int) and not isinstance(n, bool) and n >= 0:
                out.append((bound, name, f"{col} IS NOT NULL AND length({col}) {op} {n}"))
        pattern = f.get("pattern")
        if dialect == "postgres" and isinstance(pattern, str) and pattern and "(?P" not in pattern:
            out.append(("pattern", name, f"{col} IS NOT NULL AND {col}::text !~ {_lit(pattern)}"))
    return out


def sql_checks(schema: Mapping[str, Any], dialect: str) -> list[Check]:
    if dialect not in ("sqlite", "postgres"):
        raise ValueError(f"unknown dialect {dialect!r}; use 'sqlite' or 'postgres'")
    specs, _ = table_specs(schema)
    found: list[tuple[str, str, str, str]] = []          # entity, check, column, count query
    for t in specs:
        table = quote_ident(t.name)
        if t.primary_key:
            keys = ", ".join(quote_ident(k) for k in t.primary_key)
            any_null = " OR ".join(f"{quote_ident(k)} IS NULL" for k in t.primary_key)
            found.append((t.name, "primary_key_null", ",".join(t.primary_key),
                          f"SELECT count(*) FROM {table} WHERE {any_null}"))
            found.append((t.name, "primary_key_duplicate", ",".join(t.primary_key), _dup_sql(table, t.primary_key)))
        for u in t.uniques:
            found.append((t.name, "unique_duplicate", ",".join(u), _dup_sql(table, u)))
        for fk in t.foreign_keys:
            parent = quote_ident(fk.parent)
            set_ = " AND ".join(f"c.{quote_ident(k)} IS NOT NULL" for k in fk.columns)
            join = " AND ".join(f"p.{quote_ident(pk)} = c.{quote_ident(ck)}"
                                for pk, ck in zip(fk.parent_columns, fk.columns))
            found.append((t.name, f"foreign_key_orphan:{fk.parent}", ",".join(fk.columns),
                          f"SELECT count(*) FROM {table} c WHERE {set_} "
                          f"AND NOT EXISTS (SELECT 1 FROM {parent} p WHERE {join})"))
        for c in t.columns:
            for check, column, where in _column_checks(t, c, dialect):
                found.append((t.name, check, column, f"SELECT count(*) FROM {table} WHERE {where}"))
        if dialect == "sqlite":
            found.append((t.name, "refused_at_load", "",
                          f"SELECT count(*) FROM {quote_ident(REJECTED_TABLE)} WHERE entity = {_lit(t.name)}"))
    return [Check(f"Q{i:03d}", e, k, col, sql) for i, (e, k, col, sql) in enumerate(found, start=1)]


def _dup_sql(table: str, cols: list[str]) -> str:
    keys = ", ".join(quote_ident(k) for k in cols)
    not_null = " AND ".join(f"{quote_ident(k)} IS NOT NULL" for k in cols)
    return (f"SELECT coalesce(sum(n - 1), 0) FROM (SELECT count(*) AS n FROM {table} "
            f"WHERE {not_null} GROUP BY {keys} HAVING count(*) > 1) d")


def _statement(c: Check) -> str:
    return (f"SELECT {_lit(c.check_id)} AS check_id, {_lit(c.entity)} AS entity, "
            f"{_lit(c.check_name)} AS check_name, {_lit(c.column_name)} AS column_name, "
            f"({c.sql}) AS violations;")


def write_sql_checks(path: Path, schema: Mapping[str, Any], dialect: str) -> FileInfo:
    checks = sql_checks(schema, dialect)
    sid = schema.get("schema_id", "schema")
    with HashingSink(Path(path)) as sink:
        sink.write(f"-- {sid}: SQL check pack for {dialect}. Each query returns the number of rows breaking one\n"
                   "-- rule (for duplicates, the extra copies). A clean dataset gives 0 everywhere.\n")
        for c in checks:
            sink.write(_statement(c) + "\n")
        digest = sink.close()
    return FileInfo(path=str(path), format=f"{dialect}_checks", entity=None, records=len(checks),
                    bytes=sink.bytes, sha256=digest)


def run_sqlite_checks(db_path: Path, schema: Mapping[str, Any]) -> list[dict[str, Any]]:
    con = sqlite3.connect(Path(db_path).resolve().as_uri() + "?mode=ro", uri=True)   # percent-encoded path
    try:
        return [{"check_id": c.check_id, "entity": c.entity, "check_name": c.check_name,
                 "column_name": c.column_name, "violations": con.execute(c.sql).fetchone()[0]}
                for c in sql_checks(schema, "sqlite")]
    finally:
        con.close()


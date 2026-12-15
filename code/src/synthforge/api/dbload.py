"""Load a finished run's tables into a database the user connects to (journey step 9, "Load").

Two targets:

  * PostgreSQL: the tables go into a brand-new schema, ``synthforge_<run id>`` (``_2``, ``_3`` ... when that name is
    taken), so nothing that already exists in the user's database is touched. The tables, keys and inserts are the
    same as the downloadable PostgreSQL script (writers/tables.py): planted rows that break a primary key, NOT NULL,
    UNIQUE, a length or a type are refused one by one and listed in ``_synthforge_rejected_rows``; foreign keys are
    added ``NOT VALID`` at the end, so orphan rows stay for the user's checks. Everything runs in one transaction, so
    a failure leaves nothing behind.
  * SQLite: a new database file on the server machine (an existing file is never overwritten), written by the same
    writer as the ``sqlite`` output format.

The password is used for this one connection and is never stored or logged; error messages are scrubbed of it.
"""

from __future__ import annotations

import json
import re
import time
from pathlib import Path
from typing import Any, Mapping

from synthforge.validate.readers import FORMATS, read_format
from synthforge.writers.tables import _cols, _pg_literal, create_table_sql, table_specs, write_sqlite
from synthforge.writers.sql_insert import quote_ident

BATCH = 500                      # rows per INSERT batch; a refused batch is retried row by row
SQLITE_SUFFIXES = (".db", ".sqlite", ".sqlite3")


class LoadError(Exception):
    """A problem the user can fix (bad connection details, unreachable server, file exists)."""


# --------------------------------------------------------------------------------------------------
# reading the run
# --------------------------------------------------------------------------------------------------

def run_tables(out_dir: Path, schema: Mapping[str, Any]) -> dict[str, list[dict]]:
    """{entity: rows} as written by the run, from the first readable format (typed JSON first, as the validator)."""
    entities = {e["name"]: e for e in schema.get("entities", [])}
    for name in FORMATS:
        directory = Path(out_dir) / "data" / name
        if directory.is_dir():
            data, _ = read_format(directory, name, entities)
            if data:
                return {e: data.get(e, []) for e in entities}
    raise LoadError("This run has no table data to load (no readable files under data/).")


# --------------------------------------------------------------------------------------------------
# connection details
# --------------------------------------------------------------------------------------------------

def _scrub(message: str, target: Mapping[str, Any]) -> str:
    secret = str(target.get("password") or "")
    url = str(target.get("url") or "")
    m = re.match(r"^[a-z0-9+]+://[^:/@]*:([^@]*)@", url, re.I)
    for s in filter(None, [secret, m.group(1) if m else ""]):
        message = message.replace(s, "•••")
    return message.strip().splitlines()[0] if message.strip() else "Unknown error."


def _pg_conninfo(target: Mapping[str, Any]) -> dict[str, Any]:
    url = str(target.get("url") or "").strip()
    if url:
        if not re.match(r"^postgres(ql)?://", url, re.I):
            raise LoadError("The connection URL must start with postgresql:// (or postgres://).")
        return {"conninfo": url, "connect_timeout": 8, "application_name": "synthforge"}
    host, database, user = (str(target.get(k) or "").strip() for k in ("host", "database", "user"))
    if not host or not database or not user:
        raise LoadError("Enter the host, the database and the user (or paste a connection URL).")
    port = target.get("port") or 5432
    try:
        port = int(port)
    except (TypeError, ValueError):
        raise LoadError("The port must be a number, for example 5432.") from None
    info: dict[str, Any] = {"host": host, "port": port, "dbname": database, "user": user,
                            "connect_timeout": 8, "application_name": "synthforge"}
    if target.get("password"):
        info["password"] = str(target["password"])
    if target.get("sslmode"):
        info["sslmode"] = str(target["sslmode"])
    return info


def _connect(target: Mapping[str, Any]):
    try:
        import psycopg
    except ImportError:  # pragma: no cover - depends on the install
        raise LoadError("The PostgreSQL driver is not installed on the server (pip install 'psycopg[binary]').") from None
    info = _pg_conninfo(target)
    try:
        return psycopg.connect(**info)
    except psycopg.Error as exc:
        raise LoadError(f"Cannot connect: {_scrub(str(exc), target)}") from None


def test_connection(target: Mapping[str, Any]) -> dict:
    kind = target.get("kind")
    if kind == "sqlite":
        path = _sqlite_path(target)
        return {"ok": True, "server": "SQLite", "database": str(path), "message": "A new file will be created here."}
    if kind != "postgres":
        raise LoadError("Choose PostgreSQL or SQLite.")
    with _connect(target) as con:
        version = con.execute("SHOW server_version").fetchone()[0]
        db, user = con.execute("SELECT current_database(), current_user").fetchone()
        can_create = con.execute("SELECT has_database_privilege(current_user, current_database(), 'CREATE')").fetchone()[0]
    return {"ok": True, "server": f"PostgreSQL {version}", "database": db, "user": user, "canCreateSchema": bool(can_create),
            "message": None if can_create else f"{user} cannot create schemas in {db}; loading will fail."}


# --------------------------------------------------------------------------------------------------
# PostgreSQL
# --------------------------------------------------------------------------------------------------

def _schema_name(con, run_id: str) -> str:
    base = "synthforge_" + re.sub(r"[^a-z0-9_]", "_", run_id.lower())[:40]
    taken = {r[0] for r in con.execute("SELECT nspname FROM pg_namespace WHERE nspname LIKE %s", (base + "%",))}
    name, n = base, 1
    while name in taken:
        n += 1
        name = f"{base}_{n}"
    return name


def _load_postgres(target: Mapping[str, Any], run_id: str, schema: Mapping[str, Any], rows: Mapping[str, list]) -> dict:
    import psycopg
    specs, notes = table_specs(schema)
    tables, rejected_total = [], 0
    with _connect(target) as con:
        try:
            with con.transaction():
                ns = _schema_name(con, run_id)
                con.execute(f"CREATE SCHEMA {quote_ident(ns)}")
                con.execute(f"SET LOCAL search_path TO {quote_ident(ns)}")
                for spec in specs:
                    con.execute(create_table_sql(spec, "postgres", inline_foreign_keys=False))
                con.execute("CREATE TABLE _synthforge_rejected_rows (entity TEXT, row_number INTEGER, reason TEXT, row_json TEXT)")
                for spec in specs:
                    table, cols = quote_ident(spec.name), _cols(spec.layout.names)
                    delims = [c.column.array_delimiter for c in spec.columns]
                    values = [f"({', '.join(_pg_literal(v, d) for v, d in zip(spec.layout.values(r), delims))})"
                              for r in rows.get(spec.name, [])]
                    loaded, refused = 0, []
                    for start in range(0, len(values), BATCH):
                        chunk = values[start:start + BATCH]
                        try:
                            with con.transaction():           # savepoint: a refused batch rolls back alone
                                con.execute(f"INSERT INTO {table} ({cols}) VALUES {', '.join(chunk)}")
                            loaded += len(chunk)
                        except psycopg.Error:
                            for i, v in enumerate(chunk, start=start):
                                try:
                                    with con.transaction():
                                        con.execute(f"INSERT INTO {table} ({cols}) VALUES {v}")
                                    loaded += 1
                                except psycopg.Error as exc:
                                    refused.append((i + 1, _scrub(str(exc), target)))
                    for number, reason in refused:
                        row = rows[spec.name][number - 1]
                        con.execute("INSERT INTO _synthforge_rejected_rows VALUES (%s, %s, %s, %s)",
                                    (spec.name, number, reason, json.dumps(row, default=str, ensure_ascii=False)))
                    rejected_total += len(refused)
                    tables.append({"entity": spec.name, "rows": len(values), "loaded": loaded, "refused": len(refused),
                                   "reasons": sorted({r for _, r in refused})[:3]})
                for spec in specs:
                    for fk in spec.foreign_keys:
                        con.execute(f"ALTER TABLE {quote_ident(spec.name)} ADD CONSTRAINT {quote_ident(fk.name)} "
                                    f"FOREIGN KEY ({_cols(fk.columns)}) REFERENCES {quote_ident(fk.parent)} "
                                    f"({_cols(fk.parent_columns)}) NOT VALID")
                db = con.execute("SELECT current_database()").fetchone()[0]
        except psycopg.Error as exc:
            raise LoadError(f"Loading failed, nothing was kept: {_scrub(str(exc), target)}") from None
    return {"kind": "postgres", "database": db, "schema": ns, "tables": tables, "refused": rejected_total, "notes": notes,
            "query": f"SET search_path TO {quote_ident(ns)};"}


# --------------------------------------------------------------------------------------------------
# SQLite
# --------------------------------------------------------------------------------------------------

def _sqlite_path(target: Mapping[str, Any]) -> Path:
    raw = str(target.get("path") or "").strip()
    if not raw:
        raise LoadError("Enter the path of the new database file, for example C:\\data\\synthforge.db.")
    path = Path(raw).expanduser()
    if path.suffix.lower() not in SQLITE_SUFFIXES:
        raise LoadError(f"The file name must end in {', '.join(SQLITE_SUFFIXES)}.")
    if path.exists():
        raise LoadError(f"{path} already exists. Choose a new file name; an existing file is never overwritten.")
    if not path.parent.is_dir():
        raise LoadError(f"The folder {path.parent} does not exist on the server.")
    return path


def _load_sqlite(target: Mapping[str, Any], schema: Mapping[str, Any], rows: Mapping[str, list]) -> dict:
    import sqlite3
    path = _sqlite_path(target)
    info = write_sqlite(path, schema, rows)
    con = sqlite3.connect(path)
    try:
        refused = dict(con.execute("SELECT entity, COUNT(*) FROM _synthforge_rejected_rows GROUP BY entity").fetchall())
    except sqlite3.Error:
        refused = {}
    finally:
        con.close()
    tables = [{"entity": e, "rows": len(r), "loaded": len(r) - refused.get(e, 0), "refused": refused.get(e, 0), "reasons": []}
              for e, r in rows.items()]
    return {"kind": "sqlite", "database": str(path), "schema": None, "tables": tables,
            "refused": sum(refused.values()), "notes": info.get("notes", []), "query": None}


# --------------------------------------------------------------------------------------------------

def load_run(target: Mapping[str, Any], run_id: str, out_dir: Path, schema: Mapping[str, Any]) -> dict:
    started = time.time()
    rows = run_tables(out_dir, schema)
    kind = target.get("kind")
    if kind == "postgres":
        result = _load_postgres(target, run_id, schema, rows)
    elif kind == "sqlite":
        result = _load_sqlite(target, schema, rows)
    else:
        raise LoadError("Choose PostgreSQL or SQLite.")
    return {**result, "runId": run_id, "elapsedMs": int((time.time() - started) * 1000)}

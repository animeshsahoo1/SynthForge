"""Module 3 real-table outputs: SQLite database and PostgreSQL script, with keys, and defects kept visible."""

from __future__ import annotations

import glob
import json
import os
import shutil
import socket
import sqlite3
import subprocess
import tempfile
from datetime import date, datetime, timezone
from decimal import Decimal
from pathlib import Path

import pytest

from synthforge.planner import default_stages
from synthforge.runner import run
from synthforge.schema_service.canonical import SchemaImportError
from synthforge.writers import SCHEMA_WRITERS, write_postgres, write_sqlite
from synthforge.writers.tables import REJECTED_TABLE, column_type, create_table_sql, table_specs

SCHEMA = {
    "schema_id": "shop", "schema_version": "1.0.0",
    "entities": [
        # children listed first on purpose: tables must still be created parents first
        {"name": "orders", "primary_key": ["order_id"], "fields": [
            {"name": "order_id", "type": "string", "required": True, "max_length": 10},
            {"name": "customer_id", "type": "string", "required": True},
            {"name": "qty", "type": "integer", "required": True, "min": 1},
            {"name": "amount", "type": "decimal", "scale": 2, "required": True},
            {"name": "paid", "type": "boolean"},
            {"name": "day", "type": "date"},
            {"name": "at", "type": "timestamp"},
            {"name": "ref", "type": "uuid"},
            {"name": "ship", "type": "object", "required": True, "fields": [
                {"name": "city", "type": "string", "required": True},
                {"name": "geo", "type": "object", "fields": [
                    {"name": "lat", "type": "decimal", "scale": 4, "required": True}]}]},
            {"name": "tags", "type": "array", "items": {"type": "category"}, "csv_delimiter": ";"},
            {"name": "note", "type": "text"},
        ]},
        {"name": "customers", "primary_key": ["customer_id"], "fields": [
            {"name": "customer_id", "type": "string", "required": True},
            {"name": "email", "type": "email", "required": True, "unique": True, "max_length": 40},
        ]},
    ],
    "relationships": [{"relationship_id": "REL1", "parent": "customers", "parent_key": ["customer_id"],
                       "child": "orders", "child_key": ["customer_id"]}],
}


def order(i, **over):
    row = {"_row_id": i, "_position": i + 1, "order_id": f"O{i}", "customer_id": "C1", "qty": 2,
           "amount": Decimal("9.90"), "paid": True, "day": date(2026, 12, 5),
           "at": datetime(2026, 12, 5, 10, 30, tzinfo=timezone.utc), "ref": "0b5c8d7e-1f2a-4b3c-8d9e-0f1a2b3c4d5e",
           "ship": {"city": "Springfield", "geo": {"lat": Decimal("12.3400")}}, "tags": ["A", "B"], "note": "ok"}
    row.update(over)
    return row


CUSTOMERS = [{"customer_id": "C1", "email": "a@example.test"}, {"customer_id": "C2", "email": "b@example.test"}]


def rows(orders):
    return {"customers": CUSTOMERS, "orders": orders}


def query(db: Path, sql: str, *args):
    con = sqlite3.connect(db)
    try:
        return con.execute(sql, args).fetchall()
    finally:
        con.close()


# ---------------------------------------------------------------- table definitions

def test_specs_order_keys_and_not_null():
    specs, notes = table_specs(SCHEMA)
    assert notes == []
    assert [s.name for s in specs] == ["customers", "orders"]           # parents first
    orders = specs[1]
    nn = {c.column.name: c.not_null for c in orders.columns}
    assert nn["order_id"] and nn["ship.city"] and not nn["paid"]
    assert not nn["ship.geo.lat"]          # required, but inside an optional object: may be null
    assert orders.primary_key == ["order_id"]
    assert [(f.name, f.columns, f.parent) for f in orders.foreign_keys] == [("fk_REL1", ["customer_id"], "customers")]
    assert specs[0].uniques == [["email"]]


def test_column_types_per_dialect():
    specs, _ = table_specs(SCHEMA)
    types = {c.column.name: (column_type(c, "sqlite"), column_type(c, "postgres")) for c in specs[1].columns}
    assert types["qty"] == ("INTEGER", "BIGINT")
    assert types["amount"] == ("TEXT", "NUMERIC(38, 2)")
    assert types["paid"] == ("BOOLEAN", "BOOLEAN")
    assert types["day"] == ("TEXT", "DATE") and types["at"] == ("TEXT", "TIMESTAMPTZ")
    assert types["ref"] == ("TEXT", "UUID") and types["order_id"] == ("TEXT", "VARCHAR(10)")
    assert types["tags"] == ("TEXT", "TEXT") and types["note"] == ("TEXT", "TEXT")


def test_composite_keys_unique_parent_and_bad_relationships():
    schema = {"entities": [
        {"name": "p", "primary_key": ["a", "b"], "fields": [{"name": "a", "type": "integer"},
                                                            {"name": "b", "type": "integer"},
                                                            {"name": "code", "type": "string"}]},
        {"name": "c", "primary_key": ["missing_col"], "fields": [{"name": "a", "type": "integer"},
                                                                 {"name": "b", "type": "integer"},
                                                                 {"name": "code", "type": "string"}]},
    ], "relationships": [
        {"parent": "p", "parent_key": ["a", "b"], "child": "c", "child_key": ["a", "b"]},
        {"relationship_id": "R2", "parent": "p", "parent_key": ["code"], "child": "c", "child_key": ["code"]},
        {"relationship_id": "R3", "parent": "ghost", "parent_key": ["x"], "child": "c", "child_key": ["x"]},
        {"relationship_id": "R4", "parent": "p", "parent_key": ["a"], "child": "c", "child_key": ["a", "b"]},
        {"relationship_id": "R5", "parent": "p", "parent_key": ["nope"], "child": "c", "child_key": ["a"]},
    ]}
    specs, notes = table_specs(schema)
    p, c = specs
    assert p.primary_key == ["a", "b"] and p.uniques == [["code"]]      # R2 needs a unique parent column
    assert c.primary_key == [] and [f.name for f in c.foreign_keys] == ["fk_REL1", "fk_R2"]
    assert len(notes) == 4 and any("missing_col" in n for n in notes)
    assert any(n.startswith("R3") for n in notes) and any(n.startswith("R4") for n in notes)
    assert any(n.startswith("R5") and "nope" in n for n in notes)
    ddl = create_table_sql(p, "postgres", inline_foreign_keys=False)
    assert 'PRIMARY KEY ("a", "b")' in ddl and 'UNIQUE ("code")' in ddl


def test_identifiers_are_quoted():
    schema = {"entities": [{"name": 'we"ird', "primary_key": [], "fields": [{"name": "select", "type": "string"}]}]}
    specs, _ = table_specs(schema)
    assert create_table_sql(specs[0], "sqlite", True).startswith('CREATE TABLE "we""ird" (\n  "select" TEXT')


# ---------------------------------------------------------------- SQLite

def test_sqlite_values_round_trip(tmp_path):
    db = tmp_path / "shop.sqlite"
    info = write_sqlite(db, SCHEMA, rows([order(1), order(2, ship={"city": "O'Hare ☃"}, tags=None, note=None)]))
    assert info["format"] == "sqlite" and info["records"] == 4 and info["entity"] is None
    assert info["load"] == {"customers": {"inserted": 2, "rejected": 0}, "orders": {"inserted": 2, "rejected": 0}}
    assert info["foreign_key_violations"] == {"fk_REL1": 0} and "notes" not in info
    got = query(db, 'SELECT order_id, qty, amount, paid, day, at, "ship.city", "ship.geo.lat", tags, note '
                    "FROM orders ORDER BY order_id")
    assert got[0] == ("O1", 2, "9.90", 1, "2026-12-05", "2026-12-05T10:30:00Z", "Springfield", "12.3400", "A;B", "ok")
    assert query(db, "SELECT sum(amount), max(amount) > 5 FROM orders") == [(19.8, 1)]   # still computes
    assert got[1][6:] == ("O'Hare ☃", None, None, None)      # missing nested object -> NULL leaf
    cols = [r[1] for r in query(db, "PRAGMA table_info(orders)")]
    assert "_row_id" not in cols and "ship.geo.lat" in cols
    assert not db.with_name("shop.sqlite.tmp").exists()


def test_sqlite_keeps_defects_and_records_refusals(tmp_path):
    db = tmp_path / "d.sqlite"
    data = [
        order(1),
        order(1, note="duplicate key"),               # DUPLICATE_KEY -> refused
        order(3, qty=None),                           # required null -> refused
        order(4, customer_id="C404"),                 # orphan -> kept, counted
        order(5, qty="abc"),                          # INVALID_TYPE -> kept as text
        order(6, ship="not-an-object"),               # WRONG_NESTING -> raw value in first leaf
        {k: v for k, v in order(7).items() if k != "paid"},   # missing optional -> NULL
    ]
    info = write_sqlite(db, SCHEMA, rows(data))
    assert info["load"]["orders"] == {"inserted": 5, "rejected": 2}
    assert info["foreign_key_violations"] == {"fk_REL1": 1}
    rej = query(db, f"SELECT entity, row_number, reason, row_json FROM {REJECTED_TABLE} ORDER BY row_number")
    assert [(r[0], r[1]) for r in rej] == [("orders", 2), ("orders", 3)]
    assert "UNIQUE" in rej[0][2] and "NOT NULL" in rej[1][2]
    assert json.loads(rej[0][3])["note"] == "duplicate key" and "_row_id" not in json.loads(rej[0][3])
    assert query(db, "SELECT qty, typeof(qty) FROM orders WHERE order_id='O5'") == [("abc", "text")]
    assert query(db, 'SELECT "ship.city" FROM orders WHERE order_id=\'O6\'') == [("not-an-object",)]
    assert query(db, "SELECT paid FROM orders WHERE order_id='O7'") == [(None,)]
    assert query(db, "PRAGMA foreign_key_check(orders)")[0][0] == "orders"


def test_sqlite_unique_field_refuses_duplicate(tmp_path):
    db = tmp_path / "u.sqlite"
    cust = CUSTOMERS + [{"customer_id": "C3", "email": "a@example.test"}]
    info = write_sqlite(db, SCHEMA, {"customers": cust, "orders": []})
    assert info["load"]["customers"] == {"inserted": 2, "rejected": 1}
    assert info["load"]["orders"] == {"inserted": 0, "rejected": 0}


def test_sqlite_odd_values(tmp_path):
    schema = {"entities": [{"name": "t", "primary_key": [], "fields": [
        {"name": "n", "type": "integer"}, {"name": "f", "type": "decimal"},
        {"name": "o", "type": "string"}, {"name": "b", "type": "string"}]}]}
    db = tmp_path / "o.sqlite"
    data = [{"n": 2 ** 70, "f": float("nan"), "o": {"x": [1, 2]}, "b": b"\x00\x01"},
            {"n": -(2 ** 63), "f": float("inf"), "o": [1, {"y": None}], "b": "tab\tnew\nline"}]
    info = write_sqlite(db, schema, {"t": data})
    assert info["records"] == 2
    got = query(db, "SELECT n, typeof(n), f, o, b FROM t")
    assert got[0][1:] == ("real", "nan", '{"x": [1, 2]}', b"\x00\x01")    # beyond 64 bits: SQLite limit
    assert got[1][:3] == (-(2 ** 63), "integer", "inf") and got[1][4] == "tab\tnew\nline"


def test_sqlite_self_reference_and_cycle(tmp_path):
    schema = {"entities": [
        {"name": "staff", "primary_key": ["id"], "fields": [{"name": "id", "type": "integer", "required": True},
                                                             {"name": "boss", "type": "integer"},
                                                             {"name": "team", "type": "integer"}]},
        {"name": "teams", "primary_key": ["id"], "fields": [{"name": "id", "type": "integer", "required": True},
                                                             {"name": "lead", "type": "integer"}]},
    ], "relationships": [
        {"relationship_id": "SELF", "parent": "staff", "parent_key": ["id"], "child": "staff", "child_key": ["boss"]},
        {"relationship_id": "T", "parent": "teams", "parent_key": ["id"], "child": "staff", "child_key": ["team"]},
        {"relationship_id": "L", "parent": "staff", "parent_key": ["id"], "child": "teams", "child_key": ["lead"]},
    ]}
    db = tmp_path / "c.sqlite"
    info = write_sqlite(db, schema, {
        "staff": [{"id": 2, "boss": 1, "team": 1}, {"id": 1, "boss": None, "team": 1}, {"id": 3, "boss": 99, "team": 7}],
        "teams": [{"id": 1, "lead": 1}, {"id": 2, "lead": 42}]})
    assert info["load"] == {"staff": {"inserted": 3, "rejected": 0}, "teams": {"inserted": 2, "rejected": 0}}
    assert info["foreign_key_violations"] == {"fk_SELF": 1, "fk_T": 1, "fk_L": 1}


def test_sqlite_is_deterministic_and_overwrites(tmp_path):
    a, b = tmp_path / "a" / "x.sqlite", tmp_path / "b" / "x.sqlite"
    ia = write_sqlite(a, SCHEMA, rows([order(i) for i in range(50)]))
    ib = write_sqlite(b, SCHEMA, rows([order(i) for i in range(50)]))
    assert ia["sha256"] == ib["sha256"] and a.read_bytes() == b.read_bytes()
    a.with_name("x.sqlite.tmp").write_text("stale")
    ic = write_sqlite(a, SCHEMA, rows([order(i) for i in range(49)]))        # rerun over an old file
    assert ic["sha256"] != ia["sha256"] and ic["records"] == 51
    assert query(a, "SELECT count(*) FROM orders") == [(49,)]


def test_sqlite_streams_with_callable_parents_first(tmp_path):
    calls = []

    def rows_for(name):
        calls.append(name)
        yield from rows([order(i) for i in range(3)])[name]

    info = write_sqlite(tmp_path / "s.sqlite", SCHEMA, rows_for)
    assert calls == ["customers", "orders"] and info["records"] == 5


def test_sqlite_empty_schema_and_reserved_name(tmp_path):
    info = write_sqlite(tmp_path / "e.sqlite", {"entities": []}, {})
    assert info["records"] == 0 and info["load"] == {} and info["foreign_key_violations"] == {}
    with pytest.raises(ValueError, match="reserved"):
        write_sqlite(tmp_path / "r.sqlite", {"entities": [{"name": REJECTED_TABLE, "fields": []}]}, {})


# ---------------------------------------------------------------- PostgreSQL script (text)

def test_postgres_script_layout(tmp_path):
    path = tmp_path / "shop.sql"
    info = write_postgres(path, SCHEMA, rows([order(1), order(2, note="it's")]))
    text = path.read_text()
    assert info["format"] == "postgres" and info["records"] == 4 and "notes" not in info
    assert text.index('DROP TABLE IF EXISTS "orders"') < text.index('DROP TABLE IF EXISTS "customers"')
    assert text.index('CREATE TABLE "customers"') < text.index('CREATE TABLE "orders"')
    assert text.index('INSERT INTO "customers"') < text.index('INSERT INTO "orders"')
    assert text.rstrip().endswith('ALTER TABLE "orders" ADD CONSTRAINT "fk_REL1" FOREIGN KEY ("customer_id") '
                                  'REFERENCES "customers" ("customer_id") NOT VALID;')
    assert "'it''s'" in text and "TRUE" in text and "'A;B'" in text and "'2026-12-05T10:30:00Z'" in text
    assert "BEGIN" not in text                       # each row must fail alone
    assert info["bytes"] == len(path.read_bytes())


def test_postgres_notes_long_names_and_nul(tmp_path):
    long = "x" * 70
    schema = {"entities": [{"name": "t", "primary_key": [], "fields": [{"name": long, "type": "string"}]}]}
    info = write_postgres(tmp_path / "l.sql", schema, {"t": [{long: "a\x00b"}, {long: float("nan")}]})
    assert any("63-byte" in n for n in info["notes"])
    text = (tmp_path / "l.sql").read_text()
    assert "-- NOTE:" in text and "'a\\0b'" in text and "\x00" not in text and "'nan'" in text


def test_writers_registered():
    assert SCHEMA_WRITERS["sqlite"] is write_sqlite and SCHEMA_WRITERS["postgres"] is write_postgres


# ---------------------------------------------------------------- runner and pack

def test_runner_writes_tables_into_pack(tmp_path):
    config = {"config_id": "C1", "seed": 7, "volume": {"customers": 5, "orders": 20},
              "outputs": {"formats": ["sqlite", "postgres", "parquet"]}}
    res = run(SCHEMA, config, tmp_path / "pack")
    db = res.pack_root / "output/data/sqlite/shop.sqlite"
    pg = res.pack_root / "output/data/postgres/shop.sql"
    assert db.exists() and pg.exists() and res.skipped_formats == ["parquet"]
    assert res.manifest["record_counts"] == {"customers": 5, "orders": 20}   # counted without a per-entity format
    out = {o["format"]: o for o in res.manifest["outputs"]}
    assert out["sqlite"]["load"]["orders"]["inserted"] + out["sqlite"]["load"]["orders"]["rejected"] == 20
    assert "fk_REL1" in out["sqlite"]["foreign_key_violations"] and "load" not in out["postgres"]
    again = run(SCHEMA, config, tmp_path / "pack2")
    assert again.manifest["fingerprint"] == res.manifest["fingerprint"]


def test_schema_file_name_is_made_safe(tmp_path):
    from synthforge.pack import PackLayout
    lay = PackLayout(tmp_path)
    assert lay.schema_file("sqlite", "../../etc/x y").parent == tmp_path / "output/data/sqlite"
    assert lay.schema_file("sqlite", "../../etc/x y").name == "_.._etc_x_y.sqlite"
    assert lay.schema_file("postgres", "").name == "data.sql"


SCHEMA_FILES = sorted(glob.glob(str(Path(__file__).resolve().parents[3] / "samples" / "**" / "*.canonical.json"),
                            recursive=True))
SAMPLES = os.environ.get("SYNTHFORGE_SAMPLES")
if SAMPLES:
    SCHEMA_FILES += sorted(glob.glob(os.path.join(SAMPLES, "**", "*.canonical.json"), recursive=True))


def volume_for(schema_file, schema, n):
    """The volume of a config that names this schema (child volumes per parent), else n rows each.

    Looks next to the schema and, for the organisers' layout, in 03_sample_packs/*/input/.
    """
    here = Path(schema_file).parent
    places = [here.glob("*config*.json")]
    for up in list(here.parents)[:3]:
        places.append(up.glob("03_sample_packs/*/input/generation_config.json"))
    for found in places:
        for cfg_path in sorted(found):
            try:
                cfg = json.loads(cfg_path.read_text())
            except ValueError:
                continue
            ref = (cfg.get("schema") or {}).get("path") or ""
            if Path(ref).name == Path(schema_file).name and cfg.get("volume"):
                return cfg["volume"]
    return {e["name"]: n for e in schema["entities"]}


def generated_run(schema_file, schema, n, formats, out):
    """Run with the real generator (it honours lengths and patterns). A schema it refuses (keys outside the
    canonical format, kept by older team schemas) falls back to the stand-ins."""
    config = {"schema": {"path": str(schema_file)}, "seed": 1, "volume": volume_for(schema_file, schema, n),
              "outputs": {"formats": list(formats)}}
    try:
        return run(schema, config, out, default_stages())
    except SchemaImportError:
        shutil.rmtree(out, ignore_errors=True)
        return run(schema, dict(config, volume={e["name"]: n for e in schema["entities"]}), out)


@pytest.mark.parametrize("schema_file", SCHEMA_FILES, ids=lambda p: Path(p).name)
def test_every_known_schema_builds_tables(tmp_path, schema_file):
    schema = json.loads(Path(schema_file).read_text())
    config = {"seed": 1, "volume": {e["name"]: 30 for e in schema["entities"]},
              "outputs": {"formats": ["sqlite", "postgres"]}}
    res = run(schema, config, tmp_path / "p")
    db = next(Path(f["path"]) for f in res.files if f["format"] == "sqlite")
    assert "notes" not in next(f for f in res.files if f["format"] == "sqlite")
    tables = {r[0] for r in query(db, "SELECT name FROM sqlite_master WHERE type='table'")}
    assert tables == {e["name"] for e in schema["entities"]} | {REJECTED_TABLE}


# ---------------------------------------------------------------- real PostgreSQL (skipped if not installed)

def _pg_bin(name):
    return shutil.which(name)


@pytest.fixture(scope="module")
def pg():
    if not all(_pg_bin(b) for b in ("initdb", "pg_ctl", "psql")):
        pytest.skip("PostgreSQL not installed")
    root = Path(tempfile.mkdtemp(prefix="sfpg"))
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    data = root / "data"
    subprocess.run(["initdb", "-D", str(data), "-U", "sf", "-A", "trust", "-E", "UTF8", "--no-locale"],
                   check=True, capture_output=True)
    subprocess.run(["pg_ctl", "-D", str(data), "-l", str(root / "log"), "-w", "-o",
                    f"-p {port} -k {root} -c listen_addresses=''", "start"], check=True, capture_output=True)
    try:
        yield {"host": str(root), "port": str(port)}
    finally:
        subprocess.run(["pg_ctl", "-D", str(data), "-m", "immediate", "stop"], capture_output=True)
        shutil.rmtree(root, ignore_errors=True)


def psql(pg, *args, db="postgres"):
    return subprocess.run(["psql", "-X", "-h", pg["host"], "-p", pg["port"], "-U", "sf", "-d", db, *args],
                          capture_output=True, text=True)


def scalar(pg, db, sql):
    out = psql(pg, "-At", "-c", sql, db=db)
    assert out.returncode == 0, out.stderr
    return out.stdout.strip()


def test_postgres_script_loads_in_real_postgres(pg, tmp_path):
    psql(pg, "-c", "CREATE DATABASE shop")
    data = [
        order(1), order(2),
        order(1, note="dup"),                            # duplicate key -> refused
        order(4, qty="abc"),                             # bad type -> refused by PostgreSQL
        order(5, order_id="O5-way-too-long"),            # longer than VARCHAR(10) -> refused
        order(6, customer_id="C404"),                    # orphan -> kept
        order(7, ref="not-a-uuid"),                      # bad uuid -> refused
        order(8, note="quote ' backslash \\ unicode ☃"),
    ]
    script = tmp_path / "shop.sql"
    write_postgres(script, SCHEMA, rows(data))
    for attempt in (1, 2):                               # rerunnable: drops and recreates
        out = psql(pg, "-f", str(script), db="shop")
        assert out.returncode == 0
        assert out.stderr.count("ERROR:") == 4, out.stderr
        assert scalar(pg, "shop", "SELECT count(*) FROM orders") == "4"
        assert scalar(pg, "shop", "SELECT count(*) FROM customers") == "2"
    assert scalar(pg, "shop", "SELECT note FROM orders WHERE order_id='O8'") == "quote ' backslash \\ unicode ☃"
    assert scalar(pg, "shop", "SELECT amount::text || ' ' || paid::text || ' ' || at AT TIME ZONE 'UTC' "
                              "FROM orders WHERE order_id='O1'") == "9.90 true 2026-12-05 10:30:00"
    assert scalar(pg, "shop", "SELECT count(*) FROM orders o LEFT JOIN customers c USING (customer_id) "
                              "WHERE c.customer_id IS NULL") == "1"
    assert scalar(pg, "shop", "SELECT convalidated FROM pg_constraint WHERE conname='fk_REL1'") == "f"
    bad = psql(pg, "-c", "INSERT INTO orders (order_id, customer_id, qty, amount, \"ship.city\") "
                         "VALUES ('N1', 'C999', 1, 1, 'x')", db="shop")
    assert bad.returncode != 0 and "foreign key" in bad.stderr      # new orphans are refused


@pytest.mark.parametrize("schema_file", SCHEMA_FILES, ids=lambda p: Path(p).name)
def test_every_known_schema_loads_in_real_postgres(pg, tmp_path, schema_file):
    schema = json.loads(Path(schema_file).read_text())
    name = "s_" + "".join(ch if ch.isalnum() else "_" for ch in Path(schema_file).stem).lower()
    psql(pg, "-c", f"CREATE DATABASE {name}")
    res = generated_run(schema_file, schema, 30, ["postgres"], tmp_path / "p")
    script = next(Path(f["path"]) for f in res.files if f["format"] == "postgres")
    out = psql(pg, "-v", "ON_ERROR_STOP=0", "-f", str(script), db=name)
    assert out.returncode == 0 and out.stderr == "", out.stderr      # clean generated data: no row refused
    for e in schema["entities"]:
        want = str(res.manifest["record_counts"][e["name"]])
        assert scalar(pg, name, f'SELECT count(*) FROM "{e["name"]}"') == want

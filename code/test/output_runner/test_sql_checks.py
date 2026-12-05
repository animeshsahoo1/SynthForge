"""Module 3 SQL check pack: each planted problem is counted once, by its own check, in SQLite and PostgreSQL."""

from __future__ import annotations

import json
import sqlite3
import subprocess
import sys
from decimal import Decimal
from pathlib import Path

import pytest

from synthforge.runner import run
from synthforge.writers import run_sqlite_checks, write_postgres, write_sql_checks, write_sqlite
from synthforge.writers.sql_checks import sql_checks
from synthforge.writers.sql_insert import quote_ident
from synthforge.writers.tables import table_specs

from test_tables import SCHEMA_FILES, pg, psql, scalar  # noqa: F401  (pg is a fixture)

SCHEMA = {
    "schema_id": "club", "entities": [
        {"name": "teams", "primary_key": ["team_id"], "fields": [
            {"name": "team_id", "type": "string", "required": True, "pattern": "^T-[0-9]{2}$"},
            {"name": "label", "type": "string", "required": True, "min_length": 2, "max_length": 8,
             "unique": True},
        ]},
        {"name": "players", "primary_key": ["player_id"], "fields": [
            {"name": "player_id", "type": "integer", "required": True},
            {"name": "team_id", "type": "string"},
            {"name": "age", "type": "integer", "min": 16, "max": 60},
            {"name": "fee", "type": "decimal", "scale": 2, "min": 0, "max": 100},
            {"name": "joined", "type": "date", "min": "2020-01-01", "max": "2026-12-31"},
            {"name": "position", "type": "category", "enum": ["GK", "DF", "it's"]},
            {"name": "active", "type": "boolean"},
            {"name": "tags", "type": "array", "items": {"type": "category", "enum": ["A"]}},
            {"name": "home", "type": "object", "fields": [{"name": "city", "type": "string", "required": True}]},
        ]},
    ],
    "relationships": [{"relationship_id": "R1", "parent": "teams", "parent_key": ["team_id"],
                       "child": "players", "child_key": ["team_id"]}],
}

TEAMS = [{"team_id": "T-01", "label": "Reds"}, {"team_id": "T-02", "label": "Blues"}]


def player(i, **over):
    row = {"player_id": i, "team_id": "T-01", "age": 30, "fee": Decimal("50.00"), "joined": "2024-05-01",
           "position": "GK", "active": True, "tags": ["A"], "home": {"city": "X"}}
    row.update(over)
    return row


def violations(results):
    return {(r["entity"], r["check_name"], r["column_name"]): r["violations"] for r in results if r["violations"]}


def raw_db(path: Path, schema, data) -> Path:
    """Same columns as the real tables but no constraints, so the checks themselves are tested."""
    con = sqlite3.connect(path)
    specs, _ = table_specs(schema)
    from synthforge.writers.tables import column_type, sqlite_value
    con.execute("CREATE TABLE _synthforge_rejected_rows (entity TEXT, row_number INTEGER, reason TEXT, row_json TEXT)")
    for t in specs:
        con.execute(f"CREATE TABLE {quote_ident(t.name)} ("
                    + ", ".join(f"{quote_ident(c.column.name)} {column_type(c, 'sqlite')}" for c in t.columns) + ")")
        for row in data.get(t.name, []):
            con.execute(f"INSERT INTO {quote_ident(t.name)} VALUES ({', '.join('?' * len(t.columns))})",
                        [sqlite_value(v) for v in t.layout.values(row)])
    con.commit()
    con.close()
    return path


def test_clean_data_gives_zero_everywhere(tmp_path):
    db = tmp_path / "c.sqlite"
    write_sqlite(db, SCHEMA, {"teams": TEAMS, "players": [player(1), player(2, team_id=None)]})
    results = run_sqlite_checks(db, SCHEMA)
    assert results and violations(results) == {}
    assert [r["check_id"] for r in results] == [f"Q{i:03d}" for i in range(1, len(results) + 1)]


def test_each_problem_counted_once_by_its_own_check(tmp_path):
    data = {"teams": TEAMS + [{"team_id": "T-01", "label": "Reds"},          # duplicate key + duplicate label
                              {"team_id": None, "label": "R"}],               # null key, too short
            "players": [
                player(1),
                player(2, team_id="T-99"),                 # orphan
                player(3, age=12),                         # below min
                player(4, age="abc"),                      # wrong type: type only, not min/max
                player(5, fee=Decimal("150.00")),          # above max (decimal stored as text)
                player(6, fee="1O.00"),                    # not a number: type only
                player(7, joined="2019-12-31"),            # before min date
                player(8, joined="31/12/2026"),            # malformed date: type only
                player(9, position="FW"),                  # not in enum
                player(10, position="it's"),               # quote inside an enum value is fine
                player(11, active=5),                      # boolean out of {0, 1}
                player(12, tags=["Z"]),                    # arrays get no enum check
                player(13, home={"city": None}),           # required inside optional object: allowed
                player(13),                                # duplicate player key
            ]}
    db = raw_db(tmp_path / "r.sqlite", SCHEMA, data)
    assert violations(run_sqlite_checks(db, SCHEMA)) == {
        ("teams", "primary_key_null", "team_id"): 1,
        ("teams", "primary_key_duplicate", "team_id"): 1,
        ("teams", "unique_duplicate", "label"): 1,
        ("teams", "min_length", "label"): 1,
        ("players", "primary_key_duplicate", "player_id"): 1,
        ("players", "foreign_key_orphan:teams", "team_id"): 1,
        ("players", "min", "age"): 1,
        ("players", "type", "age"): 1,
        ("players", "max", "fee"): 1,
        ("players", "type", "fee"): 1,
        ("players", "min", "joined"): 1,
        ("players", "type", "joined"): 1,
        ("players", "enum", "position"): 1,
        ("players", "type", "active"): 1,
    }


def test_duplicates_count_extra_copies_and_ignore_null_keys(tmp_path):
    schema = {"entities": [{"name": "t", "primary_key": ["a", "b"], "fields": [
        {"name": "a", "type": "integer", "required": True}, {"name": "b", "type": "integer", "required": True}]}]}
    rows = [{"a": 1, "b": 1}] * 3 + [{"a": 2, "b": None}] * 2 + [{"a": 3, "b": 3}]
    v = violations(run_sqlite_checks(raw_db(tmp_path / "d.sqlite", schema, {"t": rows}), schema))
    assert v == {("t", "primary_key_duplicate", "a,b"): 2, ("t", "primary_key_null", "a,b"): 2}


def test_refused_rows_are_reported(tmp_path):
    db = tmp_path / "f.sqlite"
    write_sqlite(db, SCHEMA, {"teams": TEAMS, "players": [player(1), player(1), player(2, team_id="T-77")]})
    assert violations(run_sqlite_checks(db, SCHEMA)) == {("players", "refused_at_load", ""): 1,
                                                         ("players", "foreign_key_orphan:teams", "team_id"): 1}


def test_required_null_in_raw_table(tmp_path):
    db = raw_db(tmp_path / "n.sqlite", SCHEMA, {"teams": [{"team_id": "T-03", "label": None}]})
    assert violations(run_sqlite_checks(db, SCHEMA)) == {("teams", "required_null", "label"): 1}


def test_dialect_differences_and_errors():
    lite = {(c.check_name, c.column_name) for c in sql_checks(SCHEMA, "sqlite")}
    pgc = {(c.check_name, c.column_name) for c in sql_checks(SCHEMA, "postgres")}
    assert ("pattern", "team_id") in pgc and ("pattern", "team_id") not in lite
    assert ("type", "age") in lite and ("type", "age") not in pgc
    assert ("refused_at_load", "") in lite and ("refused_at_load", "") not in pgc
    assert not any(c == "enum" and col == "tags" for c, col in lite | pgc)
    with pytest.raises(ValueError):
        sql_checks(SCHEMA, "oracle")


def test_check_file_runs_line_by_line(tmp_path):
    db = tmp_path / "x.sqlite"
    write_sqlite(db, SCHEMA, {"teams": TEAMS, "players": [player(1)]})
    info = write_sql_checks(tmp_path / "x.checks.sql", SCHEMA, "sqlite")
    lines = [ln for ln in (tmp_path / "x.checks.sql").read_text().splitlines() if not ln.startswith("--")]
    assert info["records"] == len(lines) and info["format"] == "sqlite_checks"
    con = sqlite3.connect(db)
    got = [con.execute(ln).fetchone() for ln in lines]
    assert all(len(r) == 5 and r[4] == 0 for r in got)


def test_path_with_quote_space_and_hash(tmp_path):
    folder = tmp_path / ("it's #1" if sys.platform == "win32" else "it's #1 ?")  # Windows forbids "?" in names
    folder.mkdir()
    db = folder / "q.sqlite"
    write_sqlite(db, SCHEMA, {"teams": TEAMS, "players": []})
    assert violations(run_sqlite_checks(db, SCHEMA)) == {}


def test_runner_writes_check_packs(tmp_path):
    config = {"seed": 3, "volume": {"teams": 4, "players": 10}, "outputs": {"formats": ["sqlite", "postgres", "csv"]}}
    res = run(SCHEMA, config, tmp_path / "p")
    data = res.pack_root / "output/data"
    assert (data / "sqlite/club.checks.sql").exists() and (data / "postgres/club.checks.sql").exists()
    assert not (data / "csv/club.checks.sql").exists()
    fmts = sorted(o["format"] for o in res.manifest["outputs"])
    assert "sqlite_checks" in fmts and "postgres_checks" in fmts


def test_check_pack_never_overwrites_a_schema_called_checks(tmp_path):
    schema = dict(SCHEMA, schema_id="checks")
    res = run(schema, {"seed": 1, "volume": {"teams": 2, "players": 2}, "outputs": {"formats": ["postgres"]}},
              tmp_path / "p")
    names = sorted(Path(f["path"]).name for f in res.files if f["format"].startswith("postgres"))
    assert names == ["checks.checks.sql", "checks.sql"]


@pytest.mark.parametrize("schema_file", SCHEMA_FILES, ids=lambda p: Path(p).name)
def test_every_known_schema_checks_run_in_sqlite(tmp_path, schema_file):
    schema = json.loads(Path(schema_file).read_text())
    res = run(schema, {"seed": 1, "volume": {e["name"]: 20 for e in schema["entities"]},
                       "outputs": {"formats": ["sqlite"]}}, tmp_path / "p")
    db = next(Path(f["path"]) for f in res.files if f["format"] == "sqlite")
    results = run_sqlite_checks(db, schema)
    assert len(results) >= len(schema["entities"])
    assert all(isinstance(r["violations"], int) for r in results)


# ---------------------------------------------------------------- real PostgreSQL

def pg_checks(pg, db, path):
    out = psql(pg, "-At", "-F", "\t", "-f", str(path), db=db)
    assert out.returncode == 0 and out.stderr == "", out.stderr
    rows = [ln.split("\t") for ln in out.stdout.splitlines() if ln]
    return {(r[1], r[2], r[3]): int(r[4]) for r in rows if int(r[4])}, len(rows)


def test_postgres_check_pack_counts(pg, tmp_path):
    psql(pg, "-c", "CREATE DATABASE club")
    data = {"teams": TEAMS + [{"team_id": "T-3", "label": "Greens"}],            # breaks the pattern
            "players": [player(1), player(2, team_id="T-99"), player(3, age=70),
                        player(4, position="FW"), player(5, joined="2030-01-01")]}
    write_postgres(tmp_path / "club.sql", SCHEMA, data)
    assert psql(pg, "-f", str(tmp_path / "club.sql"), db="club").stderr == ""
    info = write_sql_checks(tmp_path / "club.checks.sql", SCHEMA, "postgres")
    got, n = pg_checks(pg, "club", tmp_path / "club.checks.sql")
    assert n == info["records"]
    assert got == {("teams", "pattern", "team_id"): 1, ("players", "foreign_key_orphan:teams", "team_id"): 1,
                   ("players", "max", "age"): 1, ("players", "enum", "position"): 1,
                   ("players", "max", "joined"): 1}


@pytest.mark.parametrize("schema_file", SCHEMA_FILES, ids=lambda p: Path(p).name)
def test_every_known_schema_checks_run_in_postgres(pg, tmp_path, schema_file):
    schema = json.loads(Path(schema_file).read_text())
    name = "k_" + "".join(ch if ch.isalnum() else "_" for ch in Path(schema_file).stem).lower()
    psql(pg, "-c", f"CREATE DATABASE {name}")
    res = run(schema, {"seed": 1, "volume": {e["name"]: 20 for e in schema["entities"]},
                       "outputs": {"formats": ["postgres"]}}, tmp_path / "p")
    script = next(Path(f["path"]) for f in res.files if f["format"] == "postgres")
    checks = next(Path(f["path"]) for f in res.files if f["format"] == "postgres_checks")
    assert psql(pg, "-f", str(script), db=name).stderr == ""
    _, n = pg_checks(pg, name, checks)          # every query (patterns included) is valid PostgreSQL
    assert n == len(sql_checks(schema, "postgres"))

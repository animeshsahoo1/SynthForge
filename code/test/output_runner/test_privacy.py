"""Module 3 privacy gate: definitions pass, data and secrets are blocked with a reason."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from synthforge.privacy import check_upload, luhn_ok

DDL = """-- library
CREATE TABLE members (
  member_id INTEGER PRIMARY KEY,
  email VARCHAR(80) NOT NULL,       -- e.g. ana@example.test
  status VARCHAR(10) CHECK (status IN ('ACTIVE','LAPSED'))
);"""
CANONICAL = json.dumps({"schema_id": "s", "entities": [{"name": "t", "fields": [{"name": "id", "type": "integer"}]}]})
DICTIONARY = "field_name,data_type,required\nfull_name,string,true\nage,integer,false\n"


@pytest.mark.parametrize("text,name", [(DDL, "x.sql"), (CANONICAL, "x.json"), (DICTIONARY, "x.csv")])
def test_definitions_pass(text, name):
    r = check_upload(text, name)
    assert r.ok, r.issues


def blocked(text, name=None):
    r = check_upload(text, name)
    assert not r.ok
    return {i.check for i in r.issues if i.severity == "block"}


def test_sql_dump_rejected_with_line():
    r = check_upload(DDL + "\nINSERT INTO members VALUES (1, 'a@example.test', 'ACTIVE');", "dump.sql")
    issue = next(i for i in r.issues if i.check == "sql_data_statement")
    assert issue.line == 7 and "CREATE TABLE" in issue.message


def test_sql_keywords_inside_comments_are_ignored():
    assert check_upload(DDL + "\n-- do not INSERT INTO here\n/* VALUES (1) */", "x.sql").ok


def test_copy_statement_rejected():
    assert "sql_data_statement" in blocked("COPY members FROM '/tmp/m.csv';", "x.sql")


def test_json_records_rejected():
    assert "data_shaped" in blocked(json.dumps([{"name": "A", "age": 3}, {"name": "B", "age": 4}]), "x.json")
    assert "data_shaped" in blocked(json.dumps({"customer": "A", "balance": 10}), "x.json")


def test_long_examples_rejected():
    doc = {"$schema": "x", "properties": {}, "examples": [{"id": i} for i in range(25)]}
    assert "data_shaped" in blocked(json.dumps(doc), "x.json")


def test_csv_data_file_rejected():
    assert "not_a_data_dictionary" in blocked("name,email\nAna,a@example.test\n", "people.csv")


@pytest.mark.parametrize("snippet,check", [
    ("-- CONFIDENTIAL", "label"),
    ("-- source: PROD", "label"),
    ("-- loaded from customer data", "label"),
    ("-- api_key = Zx81Kq0pLmN3vB7c", "credential"),
    ("-- -----BEGIN RSA PRIVATE KEY-----", "credential"),
    ("-- contact jane.doe@realbank.com", "personal_value"),
    ("-- card 4012 8888 8888 1881", "personal_value"),
    ("-- id 123-45-6789", "personal_value"),
])
def test_content_scans_block(snippet, check):
    assert check in blocked(DDL + "\n" + snippet, "x.sql")


def test_messages_never_echo_the_secret():
    r = check_upload(DDL + "\n-- password: Hunter2Secret!", "x.sql")
    assert all("Hunter2Secret" not in i.message for i in r.issues)


def test_sensitive_names_only_warn():
    r = check_upload("CREATE TABLE p (ssn VARCHAR(11), salary NUMERIC(10,2));", "x.sql")
    assert r.ok and r.warnings and "ssn" in r.warnings[0].message


def test_size_limit(monkeypatch):
    monkeypatch.setenv("SYNTHFORGE_MAX_UPLOAD_MB", "0.001")
    assert "size_limit" in blocked("CREATE TABLE t (a INT);" + " " * 2000, "x.sql")


def test_luhn():
    assert luhn_ok("4111111111111111") and not luhn_ok("4111111111111112")


def test_team_schemas_pass_if_present():
    """Our own fictional schemas must pass the gate (skipped when the folder is not in the repo)."""
    root = Path(__file__).resolve().parents[3] / "samples"
    files = [p for p in root.rglob("*") if p.suffix in (".sql", ".json", ".csv") and p.is_file()]
    if not files:
        pytest.skip("no sample schemas committed yet")
    for p in files:
        r = check_upload(p.read_text(encoding="utf-8"), p.name)
        assert r.ok, (p.name, r.issues)

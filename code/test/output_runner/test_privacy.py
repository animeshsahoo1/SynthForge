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


def test_definitions_pass():
    """SQL DDL, canonical JSON and a data dictionary CSV all pass."""
    for text, name in [(DDL, "x.sql"), (CANONICAL, "x.json"), (DICTIONARY, "x.csv")]:
        r = check_upload(text, name)
        assert r.ok, (name, r.issues)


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


def test_content_scans_block():
    for snippet, check in [("-- CONFIDENTIAL", "label"),
                           ("-- api_key = Zx81Kq0pLmN3vB7c", "credential"),
                           ("-- contact jane.doe@realbank.com", "personal_value")]:
        assert check in blocked(DDL + "\n" + snippet, "x.sql"), snippet


def test_messages_never_echo_the_secret():
    r = check_upload(DDL + "\n-- password: Hunter2Secret!", "x.sql")
    assert all("Hunter2Secret" not in i.message for i in r.issues)


def test_sensitive_names_only_warn():
    r = check_upload("CREATE TABLE p (ssn VARCHAR(11), salary NUMERIC(10,2));", "x.sql")
    assert r.ok and r.warnings and "ssn" in r.warnings[0].message


def test_size_limit(monkeypatch):
    monkeypatch.setenv("SYNTHFORGE_MAX_UPLOAD_MB", "0.001")
    assert "size_limit" in blocked("CREATE TABLE t (a INT);" + " " * 2000, "x.sql")


# ---------------------------------------------------------------- Indian identifiers
# Every number below is made up here and given a valid check digit by the helpers; none is real.

from synthforge.privacy import gstin_ok, iban_ok, verhoeff_ok  # noqa: E402


def with_verhoeff(eleven: str) -> str:
    return next(eleven + d for d in "0123456789" if verhoeff_ok(eleven + d))


def with_gst_check(fourteen: str) -> str:
    return next(fourteen + c for c in "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ" if gstin_ok(fourteen + c))


def with_iban_check(country: str, bban: str) -> str:
    num = int("".join(str(int(ch, 36)) for ch in bban + country + "00"))
    return f"{country}{98 - num % 97:02d}{bban}"


AADHAAR = with_verhoeff("27183946501")
AADHAAR_BAD = AADHAAR[:-1] + str((int(AADHAAR[-1]) + 1) % 10)
GSTIN = with_gst_check("29BQXPK4821M1Z")
IBAN = with_iban_check("NL", "ZZZZ0417164300")
pretty = lambda d: f"{d[:4]} {d[4:8]} {d[8:]}"  # noqa: E731


def schema_with(value: str, field: str = "note") -> str:
    return json.dumps({"schema_id": "s", "entities": [{"name": "t", "fields": [
        {"name": field, "type": "string", "description": f"e.g. {value}"}]}]})


def test_checksum_helpers():
    assert luhn_ok("4111111111111111") and not luhn_ok("4111111111111112")
    assert verhoeff_ok("2363") and not verhoeff_ok("2364")            # published test vector
    assert verhoeff_ok(AADHAAR) and not verhoeff_ok(AADHAAR_BAD)
    assert gstin_ok("27AAPFU0939F1ZV") and not gstin_ok("27AAPFU0939F1ZW")
    assert iban_ok("GB82 WEST 1234 5698 7654 32") and not iban_ok("GB82 WEST 1234 5698 7654 33")
    assert iban_ok(IBAN) and not iban_ok("XX" + IBAN[2:]) and not iban_ok(IBAN + "1")


CASES = [
    ("BQXPK4821M", "PAN"),
    (pretty(AADHAAR), "Aadhaar"),
    ("+91 98201 47365", "mobile"),
    (GSTIN, "GSTIN"),
    (IBAN, "IBAN"),
    ("ravi.k@okaxis", "UPI"),
]


def test_indian_identifiers_blocked():
    for value, what in CASES:
        r = check_upload(schema_with(value), "s.json")
        msgs = [i.message for i in r.issues if i.severity == "block"]
        assert not r.ok and any(what in m for m in msgs), (what, r.issues)
        assert all(value not in m for m in msgs), what                         # value never echoed back


def test_plain_aadhaar_needs_the_word_on_its_line():
    assert check_upload(schema_with(AADHAAR), "s.json").ok           # any 12-digit number: too many false alarms
    r = check_upload(f"aadhaar_no: {AADHAAR}\n", "x.yaml")
    assert not r.ok and "Aadhaar" in r.issues[0].message
    assert check_upload(f"aadhaar_no: {AADHAAR_BAD}\n", "x.yaml").ok   # wrong check digit


def test_lookalikes_pass():
    values = [
        "ABCDE1234F",                 # 4th letter D is not a PAN holder type
        "^[A-Z]{5}[0-9]{4}[A-Z]$",    # a PAN pattern in a definition is fine
        pretty(AADHAAR_BAD),          # fails the Aadhaar check digit
        "9820147365", "XBQXPK4821MX", "ravi@example.test", "SKU-ABCD-1234",
        "GB82 WEST 1234 5698 7654 32",  # IBAN documentation example
        IBAN[:-1] + str((int(IBAN[-1]) + 1) % 10),   # wrong IBAN check
    ]
    for value in values:
        r = check_upload(schema_with(value), "s.json")
        assert r.ok, (value, r.issues)


def test_pan_inside_gstin_reported_once_as_gstin():
    r = check_upload(schema_with(GSTIN), "s.json")
    blocks = [i.message for i in r.issues if i.severity == "block"]
    assert len(blocks) == 1 and "GSTIN" in blocks[0]


def test_ifsc_only_warns_and_names_warn():
    r = check_upload(schema_with("HDFC0001234", field="pan_number"), "s.json")
    assert r.ok
    assert {i.check for i in r.warnings} == {"bank_code", "sensitive_field_name"}
    assert "pan_number" in next(i.message for i in r.warnings if i.check == "sensitive_field_name")
    for name in ("aadhaar_number", "gstin", "ifsc", "upi_id"):
        assert check_upload(schema_with("x", field=name), "s.json").warnings


def test_line_numbers_for_indian_ids():
    text = "a: 1\nb: 2\nc: +91 98201 47365\n"
    r = check_upload(text, "x.yaml")
    assert [i.line for i in r.issues if i.severity == "block"] == [3]


SCHEMA_SUFFIXES = (".canonical.json", ".schema.json", ".openapi.yaml", ".sql", ".data_dictionary.csv")


def test_all_known_schemas_still_pass():
    """Every definition we know (organisers', team's, repo samples) passes; data templates are not definitions."""
    found = 0
    for folder in ["samples", "../sample_data/SynthForge_Sample_Data/01_schemas", "../team_schemas"]:
        root = (Path(__file__).resolve().parents[3] / folder).resolve()
        for p in root.rglob("*"):
            if p.is_file() and p.name.endswith(SCHEMA_SUFFIXES):
                found += 1
                r = check_upload(p.read_text(encoding="utf-8"), p.name)
                assert r.ok, (str(p), r.issues)
    if not found:
        pytest.skip("no schema folders present")

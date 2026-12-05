"""Privacy gate (module 3, requirement 17): accept fictional definitions only.

check_upload(text, filename=None) -> GateResult
  blocked uploads carry one Issue per problem: which check, where (line), and why.
  Matched values are never echoed back or stored; only a masked hint is given.

Blocks: oversized files, SQL with data statements (INSERT / COPY / VALUES / LOAD DATA),
JSON that holds records instead of a definition, CSV that is not a data dictionary,
confidentiality labels, credentials, and real-looking personal values
(non-reserved emails, Luhn-valid card numbers, SSN-style numbers).
Warns: sensitive field names (ssn, password, card_number, iban, salary...), which are
allowed as fictional definitions but worth a second look.

Limits (stated in docs/PRIVACY.md): no check can reliably tell real data from fake;
a definition containing a few real-looking values in descriptions or enums can pass.
"""

from __future__ import annotations

import csv
import io
import json
import os
import re
from dataclasses import dataclass, field
from typing import Any

DEFAULT_MAX_MB = 5.0


@dataclass(frozen=True)
class Issue:
    check: str
    message: str
    line: int | None = None
    severity: str = "block"     # block | warn


@dataclass
class GateResult:
    detected: str
    issues: list[Issue] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not any(i.severity == "block" for i in self.issues)

    @property
    def warnings(self) -> list[Issue]:
        return [i for i in self.issues if i.severity == "warn"]


def max_bytes() -> int:
    try:
        mb = float(os.environ.get("SYNTHFORGE_MAX_UPLOAD_MB", DEFAULT_MAX_MB))
    except ValueError:
        mb = DEFAULT_MAX_MB
    return int(mb * 1024 * 1024)


# --------------------------------------------------------------------------- detection

def detect_kind(text: str, filename: str | None = None) -> str:
    name = (filename or "").lower()
    for ext, kind in ((".sql", "sql"), (".json", "json"), (".yaml", "yaml"), (".yml", "yaml"), (".csv", "csv")):
        if name.endswith(ext):
            return kind
    head = text.lstrip()[:2000]
    if head.startswith(("{", "[")):
        return "json"
    if re.search(r"(?im)^\s*create\s+table\b", head) or re.search(r"(?im)^\s*insert\s+into\b", head):
        return "sql"
    if re.search(r"(?m)^openapi\s*:", head):
        return "yaml"
    if "," in head.splitlines()[0] if head else False:
        return "csv"
    return "text"


# --------------------------------------------------------------------------- patterns

_LABELS = [
    (re.compile(r"\bCONFIDENTIAL\b", re.I), "confidentiality label 'confidential'"),
    (re.compile(r"\bSTRICTLY\s+PRIVATE\b", re.I), "label 'strictly private'"),
    (re.compile(r"\bINTERNAL\s+(USE\s+)?ONLY\b", re.I), "label 'internal only'"),
    (re.compile(r"\bPROD(UCTION)?\s+(DATA|EXTRACT|DUMP|COPY|SNAPSHOT)\b", re.I), "mentions a production data extract"),
    (re.compile(r"\bPROD\b"), "label 'PROD'"),
    (re.compile(r"\b(real\s+)?customer\s+(data|records?|extract)\b", re.I), "mentions customer data"),
]
_CREDENTIALS = [
    (re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"), "private key"),
    (re.compile(r"\bAKIA[0-9A-Z]{16}\b"), "cloud access key id"),
    (re.compile(r"\b(ghp|gho|ghs|github_pat)_[A-Za-z0-9_]{20,}\b"), "code-hosting token"),
    (re.compile(r"\bsk-[A-Za-z0-9_\-]{20,}\b"), "API secret key"),
    (re.compile(r"\bxox[abpr]-[A-Za-z0-9\-]{10,}\b"), "chat token"),
    (re.compile(r"\beyJ[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{10,}\b"), "bearer token (JWT)"),
    (re.compile(r"(?i)\b(password|passwd|pwd|secret|api[_-]?key|access[_-]?token)\b[\"']?\s*[:=]\s*[\"']?(?!\s*$)"
                r"(?!(null|none|true|false|string|\"?<|\$\{|\*+))[^\s\"',}]{6,}"), "credential assignment"),
]
_EMAIL = re.compile(r"\b[A-Za-z0-9._%+\-]+@([A-Za-z0-9\-]+\.)+[A-Za-z]{2,}\b")
_RESERVED_EMAIL = re.compile(r"@([A-Za-z0-9\-]+\.)*(example\.(test|com|org|net)|test|invalid|localhost)$", re.I)
_SSN = re.compile(r"(?<![\d-])(?!000|666|9\d\d)\d{3}-(?!00)\d{2}-(?!0000)\d{4}(?![\d-])")
_CARD = re.compile(r"(?<![\d])(?:\d[ -]?){12,18}\d(?![\d])")
_SENSITIVE_NAMES = re.compile(
    r"(?i)\b(ssn|social_security(_number)?|tax_id|national_id|passport(_no|_number)?|password|passwd|"
    r"card_number|card_no|pan|cvv|cvc|iban|account_number|routing_number|salary|date_of_birth|dob)\b")


def luhn_ok(digits: str) -> bool:
    total, alt = 0, False
    for ch in reversed(digits):
        d = int(ch)
        if alt:
            d = d * 2 - 9 if d > 4 else d * 2
        total += d
        alt = not alt
    return total % 10 == 0


def _mask(value: str) -> str:
    return value[:2] + "…" if len(value) > 2 else "…"


def _line_of(text: str, index: int) -> int:
    return text.count("\n", 0, index) + 1


# --------------------------------------------------------------------------- shape checks

_SQL_DATA = re.compile(r"(?im)^\s*(insert\s+into|copy\s+\S+.*\bfrom\b|load\s+data|replace\s+into|merge\s+into)\b"
                       r"|\bvalues\s*\(")


def _strip_sql_comments(text: str) -> str:
    text = re.sub(r"/\*.*?\*/", lambda m: re.sub(r"[^\n]", " ", m.group()), text, flags=re.S)
    return re.sub(r"--[^\n]*", lambda m: " " * len(m.group()), text)   # keep offsets for line numbers


def _check_sql(text: str, issues: list[Issue]) -> None:
    for m in _SQL_DATA.finditer(_strip_sql_comments(text)):
        issues.append(Issue("sql_data_statement",
                            "SQL contains a data statement (INSERT, COPY, VALUES or LOAD). "
                            "Upload table definitions (CREATE TABLE) only.", _line_of(text, m.start())))
        return


_SCHEMA_KEYS = {"entities", "properties", "openapi", "swagger", "$schema", "components", "fields",
                "definitions", "$defs", "type", "config_version", "seed", "defects", "canonical_version"}


def _check_json(text: str, issues: list[Issue]) -> None:
    try:
        doc = json.loads(text)
    except ValueError as exc:
        issues.append(Issue("parse", f"Not valid JSON: {exc.msg} (line {exc.lineno}).", exc.lineno))
        return
    if isinstance(doc, list):
        if doc and all(isinstance(x, dict) for x in doc):
            issues.append(Issue("data_shaped", f"The file is a list of {len(doc)} records, not a schema "
                                "definition. Upload the schema or data dictionary instead."))
        return
    if not isinstance(doc, dict) or not (_SCHEMA_KEYS & set(doc)):
        issues.append(Issue("data_shaped", "JSON does not look like a schema, OpenAPI document or config "
                            "(no entities, properties, openapi or $schema key)."))
        return
    _check_record_arrays(doc, issues, depth=0)


def _check_record_arrays(node: Any, issues: list[Issue], depth: int) -> None:
    """Long lists of similar objects inside a definition (e.g. 'examples') are records in disguise."""
    if depth > 40 or any(i.check == "data_shaped" for i in issues):
        return
    if isinstance(node, dict):
        for key, value in node.items():
            if (key in ("examples", "example", "data", "records", "rows", "sample", "samples")
                    and isinstance(value, list) and len(value) > 20
                    and sum(isinstance(v, dict) for v in value) > 20):
                issues.append(Issue("data_shaped", f"'{key}' holds {len(value)} record-like objects. "
                                    "Keep at most 20 short examples in a definition."))
                return
            _check_record_arrays(value, issues, depth + 1)
    elif isinstance(node, list):
        for value in node[:500]:
            _check_record_arrays(value, issues, depth + 1)


_DICT_NAME = {"field_name", "field", "name", "column", "column_name", "attribute"}
_DICT_TYPE = {"data_type", "type", "datatype", "field_type"}


def _check_csv(text: str, issues: list[Issue]) -> None:
    try:
        header = next(csv.reader(io.StringIO(text)), [])
    except csv.Error:
        header = []
    cols = {h.strip().lower() for h in header}
    if not (cols & _DICT_NAME and cols & _DICT_TYPE):
        issues.append(Issue("not_a_data_dictionary",
                            "CSV must be a data dictionary with a field-name column and a data-type column "
                            "(for example field_name,data_type,required). Raw data files are not accepted.", 1))


# --------------------------------------------------------------------------- content scans

def _scan_content(text: str, issues: list[Issue]) -> None:
    for pattern, what in _LABELS:
        m = pattern.search(text)
        if m:
            issues.append(Issue("label", f"Found {what}. SynthForge accepts fictional definitions only.",
                                _line_of(text, m.start())))
    for pattern, what in _CREDENTIALS:
        m = pattern.search(text)
        if m:
            issues.append(Issue("credential", f"Found what looks like a {what} ({_mask(m.group())}). "
                                "Remove secrets before uploading.", _line_of(text, m.start())))
    for m in _EMAIL.finditer(text):
        if not _RESERVED_EMAIL.search(m.group()):
            issues.append(Issue("personal_value", "Found an email address outside the reserved test domains "
                                f"({_mask(m.group())}). Use example.test addresses.", _line_of(text, m.start())))
            break
    m = _SSN.search(text)
    if m:
        issues.append(Issue("personal_value", "Found a number shaped like a social security number.",
                            _line_of(text, m.start())))
    for m in _CARD.finditer(text):
        digits = re.sub(r"\D", "", m.group())
        if 13 <= len(digits) <= 19 and luhn_ok(digits) and len(set(digits)) > 2:
            issues.append(Issue("personal_value", "Found a number that passes the card-number check (Luhn).",
                                _line_of(text, m.start())))
            break
    names = sorted({m.group().lower() for m in _SENSITIVE_NAMES.finditer(text)})
    if names:
        issues.append(Issue("sensitive_field_name", "Sensitive field names found: " + ", ".join(names)
                            + ". Allowed for fictional definitions; values will be generated, never copied.",
                            severity="warn"))


# --------------------------------------------------------------------------- entry point

def check_upload(text: str | bytes, filename: str | None = None) -> GateResult:
    raw = text if isinstance(text, bytes) else text.encode("utf-8", "replace")
    if len(raw) > max_bytes():
        return GateResult("unknown", [Issue("size_limit", f"File is {len(raw) / 1048576:.1f} MB; the limit is "
                                            f"{max_bytes() / 1048576:.0f} MB. Definitions are small; large files "
                                            "are usually data.")])
    if isinstance(text, bytes):
        try:
            text = text.decode("utf-8-sig")
        except UnicodeDecodeError:
            return GateResult("binary", [Issue("encoding", "File is not UTF-8 text.")])
    kind = detect_kind(text, filename)
    result = GateResult(kind)
    if kind == "sql":
        _check_sql(text, result.issues)
    elif kind == "json":
        _check_json(text, result.issues)
    elif kind == "csv":
        _check_csv(text, result.issues)
    _scan_content(text, result.issues)
    return result


__all__ = ["check_upload", "GateResult", "Issue", "detect_kind", "luhn_ok", "max_bytes"]

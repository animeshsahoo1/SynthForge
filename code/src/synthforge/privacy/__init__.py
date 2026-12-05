"""Privacy gate (module 3, requirement 17): accept fictional definitions only.

check_upload(text, filename=None) -> GateResult
  blocked uploads carry one Issue per problem: which check, where (line), and why.
  Matched values are never echoed back or stored; only a masked hint is given.

Blocks: oversized files, SQL with data statements (INSERT / COPY / VALUES / LOAD DATA),
JSON that holds records instead of a definition, CSV that is not a data dictionary,
confidentiality labels, credentials, and real-looking personal values
(non-reserved emails, Luhn-valid card numbers, SSN-style numbers, and Indian identifiers:
PAN, Aadhaar with its Verhoeff check, +91 mobile numbers, GSTIN, IBAN, UPI ids; IFSC warns).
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
    r"card_number|card_no|pan|pan_no|pan_number|aadhaar(_no|_number)?|aadhar(_no|_number)?|gstin|ifsc|"
    r"upi_id|vpa|cvv|cvc|iban|account_number|routing_number|salary|date_of_birth|dob)\b")

# Indian identifiers. Each is strict (official shape plus check digit where one exists) to avoid false alarms.
_PAN = re.compile(r"(?<![A-Za-z0-9])[A-Z]{3}[ABCFGHLJPTK][A-Z]\d{4}[A-Z](?![A-Za-z0-9])")
_AADHAAR_GROUPED = re.compile(r"(?<![\d-])[2-9]\d{3}([ -])\d{4}\1\d{4}(?![\d-])")
_AADHAAR_PLAIN = re.compile(r"(?<!\d)[2-9]\d{11}(?!\d)")
_AADHAAR_WORD = re.compile(r"(?i)aadhaa?r|uidai|(?<![a-z])uid(?![a-z])")   # also aadhaar_no, uid_number
_IN_MOBILE = re.compile(r"(?<![\d+])(?:\+91|0091)[ -]?([6-9]\d{4})[ -]?(\d{5})(?!\d)")
_GSTIN = re.compile(r"(?<![A-Za-z0-9])\d{2}[A-Z]{3}[ABCFGHLJPTK][A-Z]\d{4}[A-Z][1-9A-Z]Z[0-9A-Z](?![A-Za-z0-9])")
_IFSC = re.compile(r"(?<![A-Za-z0-9])[A-Z]{4}0[A-Z0-9]{6}(?![A-Za-z0-9])")
_IBAN = re.compile(r"(?<![A-Za-z0-9])[A-Z]{2}\d{2}(?: ?[A-Z0-9]{4}){2,7}(?: ?[A-Z0-9]{1,3})?(?![A-Za-z0-9])")
_UPI = re.compile(r"(?i)(?<![\w.@-])[\w.\-]{2,}@(okaxis|oksbi|okhdfcbank|okicici|ybl|ibl|axl|paytm|apl|upi|"
                  r"waicici|wahdfcbank|waaxis|wasbi|axisbank|icici|hdfcbank|sbi|kotak|airtel|freecharge)(?![\w.])")
# Documentation examples published by the IBAN standard: fictional, so allowed.
_EXAMPLE_IBANS = {"GB82WEST12345698765432", "DE89370400440532013000", "GB29NWBK60161331926819",
                  "FR1420041010050500013M02606"}

_VERHOEFF_D = [
    [0, 1, 2, 3, 4, 5, 6, 7, 8, 9], [1, 2, 3, 4, 0, 6, 7, 8, 9, 5], [2, 3, 4, 0, 1, 7, 8, 9, 5, 6],
    [3, 4, 0, 1, 2, 8, 9, 5, 6, 7], [4, 0, 1, 2, 3, 9, 5, 6, 7, 8], [5, 9, 8, 7, 6, 0, 4, 3, 2, 1],
    [6, 5, 9, 8, 7, 1, 0, 4, 3, 2], [7, 6, 5, 9, 8, 2, 1, 0, 4, 3], [8, 7, 6, 5, 9, 3, 2, 1, 0, 4],
    [9, 8, 7, 6, 5, 4, 3, 2, 1, 0]]
_VERHOEFF_P = [
    [0, 1, 2, 3, 4, 5, 6, 7, 8, 9], [1, 5, 7, 6, 2, 8, 3, 0, 9, 4], [5, 8, 0, 3, 7, 9, 6, 1, 4, 2],
    [8, 9, 1, 6, 0, 4, 3, 5, 2, 7], [9, 4, 5, 3, 1, 2, 6, 8, 7, 0], [4, 2, 8, 6, 5, 7, 3, 9, 0, 1],
    [2, 7, 9, 3, 8, 0, 6, 4, 1, 5], [7, 0, 4, 6, 9, 1, 3, 2, 5, 8]]


def verhoeff_ok(digits: str) -> bool:
    """Aadhaar check digit (Verhoeff)."""
    c = 0
    for i, ch in enumerate(reversed(digits)):
        c = _VERHOEFF_D[c][_VERHOEFF_P[i % 8][int(ch)]]
    return c == 0


_GST_CHARS = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"


def gstin_ok(gstin: str) -> bool:
    """GSTIN check character (mod 36 over the first 14 characters)."""
    total = 0
    for i, ch in enumerate(gstin[:14]):
        product = _GST_CHARS.index(ch) * (2 if i % 2 else 1)
        total += product // 36 + product % 36
    return _GST_CHARS[(36 - total % 36) % 36] == gstin[14]


_IBAN_LENGTHS = {"AD": 24, "AE": 23, "AT": 20, "BE": 16, "BH": 22, "CH": 21, "CY": 28, "CZ": 24, "DE": 22,
                 "DK": 18, "EE": 20, "ES": 24, "FI": 18, "FR": 27, "GB": 22, "GR": 27, "HR": 21, "HU": 28,
                 "IE": 22, "IL": 23, "IT": 27, "LU": 20, "MT": 31, "NL": 18, "NO": 15, "PL": 28, "PT": 25,
                 "QA": 29, "RO": 24, "SA": 24, "SE": 24, "SI": 19, "SK": 24, "TR": 26}


def iban_ok(iban: str) -> bool:
    """IBAN: known country length and the mod-97 check."""
    iban = iban.replace(" ", "")
    if _IBAN_LENGTHS.get(iban[:2]) != len(iban):
        return False
    moved = iban[4:] + iban[:4]
    return int("".join(str(int(ch, 36)) for ch in moved)) % 97 == 1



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
    _scan_indian_ids(text, issues)
    names = sorted({m.group().lower() for m in _SENSITIVE_NAMES.finditer(text)})
    if names:
        issues.append(Issue("sensitive_field_name", "Sensitive field names found: " + ", ".join(names)
                            + ". Allowed for fictional definitions; values will be generated, never copied.",
                            severity="warn"))


def _first(text: str, pattern: re.Pattern, keep) -> re.Match | None:
    for m in pattern.finditer(text):
        if keep(m):
            return m
    return None


def _line_text(text: str, index: int) -> str:
    start = text.rfind("\n", 0, index) + 1
    end = text.find("\n", index)
    return text[start:] if end < 0 else text[start:end]


def _scan_indian_ids(text: str, issues: list[Issue]) -> None:
    def block(m: re.Match | None, what: str, advice: str) -> None:
        if m:
            issues.append(Issue("personal_value", f"Found what looks like {what} ({_mask(m.group())}). {advice}",
                                _line_of(text, m.start())))

    gstins = [m for m in _GSTIN.finditer(text) if gstin_ok(m.group())]
    inside_gstin = {(m.start() + 2, m.start() + 12) for m in gstins}
    block(_first(text, _PAN, lambda m: (m.start(), m.end()) not in inside_gstin),
          "a PAN (Indian tax id)", "Use a made-up pattern or a generated value instead.")
    block(gstins[0] if gstins else None, "a GSTIN (Indian business tax id)", "Use a generated value instead.")

    def aadhaar(m: re.Match) -> bool:
        digits = re.sub(r"\D", "", m.group())
        return len(set(digits)) > 2 and verhoeff_ok(digits)

    m = _first(text, _AADHAAR_GROUPED, aadhaar) or _first(
        text, _AADHAAR_PLAIN, lambda m: aadhaar(m) and bool(_AADHAAR_WORD.search(_line_text(text, m.start()))))
    block(m, "an Aadhaar number (passes its check digit)", "Never put real identity numbers in a definition.")
    block(_first(text, _IN_MOBILE, lambda m: len(set(m.group(1) + m.group(2))) > 2),
          "an Indian mobile number", "Use the fictional +1-555-0100 to +1-555-0199 range.")
    block(_first(text, _IBAN, lambda m: m.group().replace(" ", "") not in _EXAMPLE_IBANS and iban_ok(m.group())),
          "an IBAN (passes its check digits)", "Use a documentation example or a generated value.")
    block(_first(text, _UPI, lambda m: True), "a UPI payment id", "Use a generated value instead.")
    m = _IFSC.search(text)
    if m:
        issues.append(Issue("bank_code", "Found what looks like an IFSC bank branch code. Branch codes are public, "
                            "but check this is not copied from real account data.",
                            _line_of(text, m.start()), severity="warn"))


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


__all__ = ["check_upload", "GateResult", "Issue", "detect_kind", "luhn_ok", "verhoeff_ok", "gstin_ok",
           "iban_ok", "max_bytes"]

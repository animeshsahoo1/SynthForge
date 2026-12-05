"""XLSX writer (Excel workbook), standard library only, laid out like the organisers' P01, P02 and P05.

One workbook for the whole schema, one sheet per entity (parents first), a header row with the same
dotted column names as CSV, one row per record. File name: the entity's name when the schema has one
entity (registrations.xlsx), otherwise the schema id (retail_orders.xlsx). Past Excel's 1,048,576 rows a
further sheet (`<name>_2`, ...) continues that entity, with the header again.

Cell values, as in the samples (never repaired):
  * integers, floats and Decimals -> plain numbers; integers of 16+ digits and decimals with more than
    15 significant digits -> text, because Excel numbers would round them
  * booleans -> TRUE/FALSE cells
  * dates -> Excel dates shown yyyy-mm-dd; timestamps -> Excel date-times (UTC) shown yyyy-mm-dd h:mm:ss.
    ISO text in a date or timestamp column is turned into a date the same way; anything that is not a
    valid date (a planted MALFORMED_DATE) or is before 1900-03-01 (outside Excel's calendar) stays text
  * text -> inline strings: '=1+1' stays text and is never run as a formula; control characters are kept
    with Excel's own `_xHHHH_` escape; text over Excel's 32,767-character cell limit is kept whole and noted
  * null and missing -> empty cell; arrays -> joined with the field's delimiter; objects in a cell -> JSON text

Deterministic: fixed zip entry dates, order and creator system (Windows and Linux would otherwise write different
bytes), so the same rows give the same bytes on any machine.
"""

from __future__ import annotations

import re
import zipfile
from datetime import date, datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any, Callable, Iterable, Mapping

from .base import FileInfo, sha256_file
from .columns import MISSING, FlatLayout
from .render import array_text, scalar_text
from .sql_insert import entity_order
from .xml_text import xml_text

MAX_ROWS = 1_048_576          # per sheet, header included
MAX_CELL_CHARS = 32_767
_EXACT_DIGITS = 15
_FIXED_DATE = (2026, 1, 1, 0, 0, 0)
_EPOCH = datetime(1899, 12, 30)
_FIRST_SAFE = datetime(1900, 3, 1)        # Excel's serials are wrong before this (1900 leap-year bug)
_DATE_STYLE, _TIMESTAMP_STYLE = 1, 2
_ISO_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_ISO_TS = re.compile(r"^\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}(\.\d{1,6})?(Z|[+-]\d{2}:\d{2})?$")

_CONTENT_TYPES_HEAD = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
                       '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
                       '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
                       '<Default Extension="xml" ContentType="application/xml"/>'
                       '<Override PartName="/xl/workbook.xml" '
                       'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
                       '<Override PartName="/xl/styles.xml" '
                       'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>')
_ROOT_RELS = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
              '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
              '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/'
              'officeDocument" Target="xl/workbook.xml"/></Relationships>')
_STYLES = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
           '<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
           '<numFmts count="2"><numFmt numFmtId="164" formatCode="yyyy-mm-dd"/>'
           '<numFmt numFmtId="165" formatCode="yyyy-mm-dd h:mm:ss"/></numFmts>'
           '<fonts count="1"><font><sz val="11"/><name val="Calibri"/></font></fonts>'
           '<fills count="2"><fill><patternFill patternType="none"/></fill>'
           '<fill><patternFill patternType="gray125"/></fill></fills>'
           '<borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders>'
           '<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>'
           '<cellXfs count="3"><xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>'
           '<xf numFmtId="164" fontId="0" fillId="0" borderId="0" xfId="0" applyNumberFormat="1"/>'
           '<xf numFmtId="165" fontId="0" fillId="0" borderId="0" xfId="0" applyNumberFormat="1"/></cellXfs>'
           '<cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles></styleSheet>')
_SHEET_HEAD = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
               '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>')
_SHEET_TAIL = "</sheetData></worksheet>"


def column_letter(index: int) -> str:
    """0 -> A, 25 -> Z, 26 -> AA."""
    out = ""
    index += 1
    while index:
        index, rem = divmod(index - 1, 26)
        out = chr(65 + rem) + out
    return out


def sheet_name(entity: str, part: int = 1) -> str:
    """Excel sheet names: at most 31 characters, none of []:*?/\\ , not empty, no leading/trailing quote."""
    base = re.sub(r"[\[\]:*?/\\]", "_", entity).strip("'") or "data"
    suffix = "" if part == 1 else f"_{part}"
    return base[: 31 - len(suffix)] + suffix


def workbook_name(schema: Mapping[str, Any]) -> str:
    """registrations (one entity) or retail_orders (the schema id), as in the samples."""
    entities = schema.get("entities", [])
    if len(entities) == 1:
        return str(entities[0]["name"])
    return str(schema.get("schema_id") or "data")


def _serial(moment: datetime) -> float | None:
    if moment.tzinfo is not None:
        moment = moment.astimezone(timezone.utc).replace(tzinfo=None)
    if moment < _FIRST_SAFE:
        return None
    delta = moment - _EPOCH
    return delta.days + (delta.seconds + delta.microseconds / 1_000_000) / 86_400


def _as_moment(value: Any, field_type: str) -> tuple[datetime, int] | None:
    """(moment, style) when the value is a real date or timestamp, else None (it stays text)."""
    if isinstance(value, datetime):
        return value, _TIMESTAMP_STYLE
    if isinstance(value, date):
        return datetime(value.year, value.month, value.day), _DATE_STYLE
    if isinstance(value, str) and field_type in ("date", "timestamp"):
        try:
            if field_type == "date" and _ISO_DATE.match(value):
                d = date.fromisoformat(value)
                return datetime(d.year, d.month, d.day), _DATE_STYLE
            if field_type == "timestamp" and _ISO_TS.match(value):
                return datetime.fromisoformat(value.replace("Z", "+00:00")), _TIMESTAMP_STYLE
        except ValueError:                    # 2026-02-30 and friends: a planted defect, keep the text
            return None
    return None


def _text_cell(ref: str, text: str) -> str:
    return f'<c r="{ref}" t="inlineStr"><is><t xml:space="preserve">{xml_text(text)}</t></is></c>'


def _cell(ref: str, value: Any, field_type: str, delimiter: str, long_cells: list[str]) -> str:
    if value is None or value is MISSING:
        return ""
    if isinstance(value, bool):
        return f'<c r="{ref}" t="b"><v>{int(value)}</v></c>'
    if isinstance(value, int):
        if abs(value) < 10 ** _EXACT_DIGITS:
            return f'<c r="{ref}" t="n"><v>{value}</v></c>'
        return _text_cell(ref, str(value))
    if isinstance(value, float):
        if value == value and abs(value) != float("inf"):
            return f'<c r="{ref}" t="n"><v>{value!r}</v></c>'
        return _text_cell(ref, repr(value))
    if isinstance(value, Decimal):
        digits = value.as_tuple().digits
        if value.is_finite() and len(digits) <= _EXACT_DIGITS:
            return f'<c r="{ref}" t="n"><v>{format(value.normalize(), "f")}</v></c>'
        return _text_cell(ref, scalar_text(value))
    moment = _as_moment(value, field_type)
    if moment is not None:
        serial = _serial(moment[0])
        if serial is not None:
            number = str(int(serial)) if serial == int(serial) else repr(serial)
            return f'<c r="{ref}" s="{moment[1]}"><v>{number}</v></c>'
    text = array_text(value, delimiter) if isinstance(value, (list, tuple)) else scalar_text(value)
    if len(text) > MAX_CELL_CHARS:
        long_cells.append(ref)
    return _text_cell(ref, text)


def _entry(name: str) -> zipfile.ZipInfo:
    info = zipfile.ZipInfo(name, date_time=_FIXED_DATE)
    info.compress_type = zipfile.ZIP_DEFLATED
    info.create_system = 3                      # "Unix" everywhere: the default records the OS the code runs on
    info.external_attr = 0o644 << 16
    return info


def write_xlsx(path: Path, schema: Mapping[str, Any],
               rows_for: Callable[[str], Iterable[Mapping[str, Any]]] | Mapping[str, Iterable[Mapping[str, Any]]],
               ) -> FileInfo:
    """One workbook, a sheet per entity in parent-first order. `rows_for` as for write_sql."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    get_rows = rows_for if callable(rows_for) else (lambda name: rows_for.get(name, ()))
    entities = {e["name"]: e for e in schema.get("entities", [])}
    order = entity_order(schema)
    sheets: list[str] = []
    unknown: set[str] = set()
    long_cells: list[str] = []
    split: list[str] = []
    records = 0

    def new_name(entity: str, part: int) -> str:
        name, n = sheet_name(entity, part), 1
        while name.lower() in (s.lower() for s in sheets):       # two long names cut to the same 31 chars
            n += 1
            name = sheet_name(entity, part)[: 31 - len(f"~{n}")] + f"~{n}"
        return name

    tmp = path.with_name(path.name + ".tmp")
    with zipfile.ZipFile(tmp, "w") as zf:
        for ename in order:
            layout = FlatLayout(entities[ename])
            letters = [column_letter(i) for i in range(len(layout.columns))]
            types = [c.field_type for c in layout.columns]
            delims = [c.array_delimiter for c in layout.columns]
            header = "".join(_text_cell(f"{letters[i]}1", n) for i, n in enumerate(layout.names))
            part = 1
            sheets.append(new_name(ename, part))
            sheet = zf.open(_entry(f"xl/worksheets/sheet{len(sheets)}.xml"), "w")
            sheet.write((_SHEET_HEAD + f'<row r="1">{header}</row>').encode())
            row_no = 1
            for row in get_rows(ename):
                if row_no >= MAX_ROWS:
                    sheet.write(_SHEET_TAIL.encode())
                    sheet.close()
                    part += 1
                    sheets.append(new_name(ename, part))
                    sheet = zf.open(_entry(f"xl/worksheets/sheet{len(sheets)}.xml"), "w")
                    sheet.write((_SHEET_HEAD + f'<row r="1">{header}</row>').encode())
                    row_no = 1
                row_no += 1
                cells = "".join(_cell(f"{letters[i]}{row_no}", v, types[i], delims[i], long_cells)
                                for i, v in enumerate(layout.values(row)))
                sheet.write(f'<row r="{row_no}">{cells}</row>'.encode("utf-8"))
                unknown.update(f"{ename}.{k}" if len(order) > 1 else k for k in layout.unknown_keys(row))
                records += 1
            sheet.write(_SHEET_TAIL.encode())
            sheet.close()
            if part > 1:
                split.append(f"{ename} ({part} sheets)")
        if not sheets:                                   # a schema without entities: one empty sheet
            sheets.append("data")
            zf.writestr(_entry("xl/worksheets/sheet1.xml"), _SHEET_HEAD + _SHEET_TAIL)

        overrides = "".join(f'<Override PartName="/xl/worksheets/sheet{i}.xml" ContentType="application/'
                            f'vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
                            for i in range(1, len(sheets) + 1))
        zf.writestr(_entry("[Content_Types].xml"), _CONTENT_TYPES_HEAD + overrides + "</Types>")
        zf.writestr(_entry("_rels/.rels"), _ROOT_RELS)
        zf.writestr(_entry("xl/workbook.xml"),
                    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
                    '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
                    'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets>'
                    + "".join(f'<sheet name="{xml_text(n, attribute=True)}" sheetId="{i}" r:id="rId{i}"/>'
                              for i, n in enumerate(sheets, start=1))
                    + "</sheets></workbook>")
        zf.writestr(_entry("xl/_rels/workbook.xml.rels"),
                    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
                    '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                    + "".join(f'<Relationship Id="rId{i}" Type="http://schemas.openxmlformats.org/officeDocument/'
                              f'2006/relationships/worksheet" Target="worksheets/sheet{i}.xml"/>'
                              for i in range(1, len(sheets) + 1))
                    + f'<Relationship Id="rId{len(sheets) + 1}" Type="http://schemas.openxmlformats.org/'
                      'officeDocument/2006/relationships/styles" Target="styles.xml"/></Relationships>')
        zf.writestr(_entry("xl/styles.xml"), _STYLES)
    tmp.replace(path)
    info = FileInfo(path=str(path), format="xlsx",
                    entity=order[0] if len(order) == 1 else "all (one sheet per entity)",
                    records=records, bytes=path.stat().st_size, sha256=sha256_file(path),
                    unknown_keys=sorted(unknown))
    notes = []
    if split:
        notes.append("more rows than one Excel sheet holds, continued on further sheets: " + ", ".join(split))
    if long_cells:
        notes.append(f"{len(long_cells)} cell(s) longer than Excel's {MAX_CELL_CHARS}-character limit, kept whole "
                     f"(first: {long_cells[0]}); Excel may ask to repair the file")
    if notes:
        info["notes"] = notes
    return info

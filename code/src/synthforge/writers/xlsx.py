"""XLSX writer (Excel workbook), standard library only. One workbook per entity, rows streamed.

Layout: one sheet named after the entity, a header row with the same dotted column names as CSV, one row per
record. Past Excel's 1,048,576 rows a further sheet (`<name>_2`, ...) continues, with the header again.

Values (never repaired):
  * integers and floats -> numbers; integers of 15+ digits and decimals with more than 15 significant digits
    -> text, because Excel numbers would round them
  * Decimal -> a number shown at its own scale (Decimal('9.90') is shown as 9.90), so a wrong scale stays visible
  * booleans -> TRUE/FALSE cells; dates and timestamps -> the same ISO text as CSV ('2026-12-05T10:30:00Z')
  * text -> inline strings: '=1+1' stays text and is never run as a formula; control characters are kept
    with Excel's own `_xHHHH_` escape; text over Excel's 32,767-character cell limit is kept whole and noted
  * null and missing -> empty cell; arrays -> joined with the field's delimiter; objects in a cell -> JSON text

Deterministic: fixed zip entry dates and order, so the same rows give the same bytes.
"""

from __future__ import annotations

import re
import zipfile
from decimal import Decimal
from pathlib import Path
from typing import Any, Iterable, Mapping

from .base import FileInfo, sha256_file
from .columns import MISSING, FlatLayout
from .render import array_text, scalar_text
from .xml_text import xml_text

MAX_ROWS = 1_048_576          # per sheet, header included
MAX_CELL_CHARS = 32_767
_EXACT_DIGITS = 15
_FIXED_DATE = (2026, 1, 1, 0, 0, 0)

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
_SHEET_HEAD = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
               '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
               '<sheetViews><sheetView workbookViewId="0"><pane ySplit="1" topLeftCell="A2" activePane="bottomLeft" '
               'state="frozen"/></sheetView></sheetViews><sheetData>')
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


class _Styles:
    """Number formats for decimals, one per scale seen: style id 1 + n shows n decimal places."""

    def __init__(self) -> None:
        self.scales: list[int] = []

    def for_scale(self, scale: int) -> int:
        if scale not in self.scales:
            self.scales.append(scale)
        return self.scales.index(scale) + 1

    def xml(self) -> str:
        fmts = "".join(f'<numFmt numFmtId="{164 + i}" formatCode="{"0." + "0" * s if s else "0"}"/>'
                       for i, s in enumerate(self.scales))
        xfs = "".join(f'<xf numFmtId="{164 + i}" fontId="0" fillId="0" borderId="0" xfId="0" applyNumberFormat="1"/>'
                      for i in range(len(self.scales)))
        return ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
                '<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
                + (f'<numFmts count="{len(self.scales)}">{fmts}</numFmts>' if self.scales else "")
                + '<fonts count="1"><font><sz val="11"/><name val="Calibri"/></font></fonts>'
                '<fills count="2"><fill><patternFill patternType="none"/></fill>'
                '<fill><patternFill patternType="gray125"/></fill></fills>'
                '<borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders>'
                '<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>'
                f'<cellXfs count="{1 + len(self.scales)}"><xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>'
                + xfs + '</cellXfs><cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles>'
                '</styleSheet>')


def _text_cell(ref: str, text: str) -> str:
    return f'<c r="{ref}" t="inlineStr"><is><t xml:space="preserve">{xml_text(text)}</t></is></c>'


def _cell(ref: str, value: Any, delimiter: str, styles: _Styles, long_cells: list[str]) -> str:
    if value is None or value is MISSING:
        return ""
    if isinstance(value, bool):
        return f'<c r="{ref}" t="b"><v>{int(value)}</v></c>'
    if isinstance(value, int):
        if abs(value) < 10 ** _EXACT_DIGITS:
            return f'<c r="{ref}"><v>{value}</v></c>'
        return _text_cell(ref, str(value))
    if isinstance(value, float):
        if value == value and abs(value) != float("inf"):
            return f'<c r="{ref}"><v>{value!r}</v></c>'
        return _text_cell(ref, repr(value))
    if isinstance(value, Decimal):
        sign, digits, exp = value.as_tuple()
        if value.is_finite() and len(digits) <= _EXACT_DIGITS and isinstance(exp, int):
            scale = max(0, -exp)
            return f'<c r="{ref}" s="{styles.for_scale(scale)}"><v>{format(value, "f")}</v></c>'
        return _text_cell(ref, scalar_text(value))
    text = array_text(value, delimiter) if isinstance(value, (list, tuple)) else scalar_text(value)
    if len(text) > MAX_CELL_CHARS:
        long_cells.append(ref)
    return _text_cell(ref, text)


def write_xlsx(path: Path, entity: Mapping[str, Any], rows: Iterable[Mapping[str, Any]]) -> FileInfo:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    layout = FlatLayout(entity)
    letters = [column_letter(i) for i in range(len(layout.columns))]
    delims = [c.array_delimiter for c in layout.columns]
    header = "".join(_text_cell(f"{letters[i]}1", n) for i, n in enumerate(layout.names))
    styles, unknown, long_cells = _Styles(), set(), []
    sheets: list[str] = []
    records = 0

    def entry(name: str) -> zipfile.ZipInfo:
        info = zipfile.ZipInfo(name, date_time=_FIXED_DATE)
        info.compress_type = zipfile.ZIP_DEFLATED
        info.external_attr = 0o644 << 16
        return info

    tmp = path.with_name(path.name + ".tmp")
    with zipfile.ZipFile(tmp, "w") as zf:
        sheet = None
        row_no = 0
        for row in rows:
            if sheet is None or row_no >= MAX_ROWS:
                if sheet is not None:
                    sheet.write(_SHEET_TAIL.encode())
                    sheet.close()
                sheets.append(sheet_name(entity["name"], len(sheets) + 1))
                sheet = zf.open(entry(f"xl/worksheets/sheet{len(sheets)}.xml"), "w")
                sheet.write((_SHEET_HEAD + f'<row r="1">{header}</row>').encode())
                row_no = 1
            row_no += 1
            cells = "".join(_cell(f"{letters[i]}{row_no}", v, delims[i], styles, long_cells)
                            for i, v in enumerate(layout.values(row)))
            sheet.write(f'<row r="{row_no}">{cells}</row>'.encode("utf-8", "surrogatepass"))
            unknown.update(layout.unknown_keys(row))
            records += 1
        if sheet is None:                            # no rows: a sheet with the header only
            sheets.append(sheet_name(entity["name"]))
            with zf.open(entry("xl/worksheets/sheet1.xml"), "w") as fh:
                fh.write((_SHEET_HEAD + f'<row r="1">{header}</row>' + _SHEET_TAIL).encode())
        else:
            sheet.write(_SHEET_TAIL.encode())
            sheet.close()

        overrides = "".join(f'<Override PartName="/xl/worksheets/sheet{i}.xml" ContentType="application/'
                            f'vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
                            for i in range(1, len(sheets) + 1))
        zf.writestr(entry("[Content_Types].xml"), _CONTENT_TYPES_HEAD + overrides + "</Types>")
        zf.writestr(entry("_rels/.rels"), _ROOT_RELS)
        zf.writestr(entry("xl/workbook.xml"),
                    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
                    '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
                    'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets>'
                    + "".join(f'<sheet name="{xml_text(n, attribute=True)}" sheetId="{i}" r:id="rId{i}"/>'
                              for i, n in enumerate(sheets, start=1))
                    + "</sheets></workbook>")
        zf.writestr(entry("xl/_rels/workbook.xml.rels"),
                    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
                    '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                    + "".join(f'<Relationship Id="rId{i}" Type="http://schemas.openxmlformats.org/officeDocument/'
                              f'2006/relationships/worksheet" Target="worksheets/sheet{i}.xml"/>'
                              for i in range(1, len(sheets) + 1))
                    + f'<Relationship Id="rId{len(sheets) + 1}" Type="http://schemas.openxmlformats.org/'
                      'officeDocument/2006/relationships/styles" Target="styles.xml"/></Relationships>')
        zf.writestr(entry("xl/styles.xml"), styles.xml())
    tmp.replace(path)
    info = FileInfo(path=str(path), format="xlsx", entity=entity["name"], records=records,
                    bytes=path.stat().st_size, sha256=sha256_file(path), unknown_keys=sorted(unknown))
    notes = []
    if len(sheets) > 1:
        notes.append(f"{records} rows exceed one Excel sheet; continued on {len(sheets)} sheets")
    if long_cells:
        notes.append(f"{len(long_cells)} cell(s) longer than Excel's {MAX_CELL_CHARS}-character limit, kept whole "
                     f"(first: {long_cells[0]}); Excel may ask to repair the file")
    if notes:
        info["notes"] = notes
    return info

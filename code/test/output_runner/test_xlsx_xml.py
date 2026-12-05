"""Module 3 XLSX and XML writers: valid files, values kept exactly, defects visible, deterministic."""

from __future__ import annotations

import json
import xml.etree.ElementTree as ET
import zipfile
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

import pytest

from synthforge.runner import run
from synthforge.writers import ENTITY_WRITERS, SCHEMA_WRITERS, write_entity
from synthforge.writers import xlsx as xlsx_mod
from synthforge.writers.xlsx import column_letter, sheet_name, workbook_name, write_xlsx
from synthforge.writers.xml_format import write_xml
from synthforge.writers.xml_text import is_xml_name, unescape_office, xml_text

from test_tables import SCHEMA_FILES

ENTITY = {"name": "events", "fields": [
    {"name": "event_id", "type": "string"},
    {"name": "qty", "type": "integer"},
    {"name": "amount", "type": "decimal", "scale": 2},
    {"name": "active", "type": "boolean"},
    {"name": "day", "type": "date"},
    {"name": "at", "type": "timestamp"},
    {"name": "loc", "type": "object", "fields": [{"name": "city", "type": "string"},
                                                 {"name": "geo", "type": "object",
                                                  "fields": [{"name": "lat", "type": "decimal"}]}]},
    {"name": "tags", "type": "array", "items": {"type": "category"}, "csv_delimiter": ";"},
    {"name": "note", "type": "text"},
]}


def row(i=1, **over):
    r = {"_row_id": i, "event_id": f"E{i}", "qty": 3, "amount": Decimal("9.90"), "active": True,
         "day": date(2026, 12, 5), "at": datetime(2026, 12, 5, 10, 30, tzinfo=timezone.utc),
         "loc": {"city": "Springfield", "geo": {"lat": Decimal("12.3400")}}, "tags": ["A", "B"], "note": "ok"}
    r.update(over)
    return r


# ---------------------------------------------------------------- helpers

def test_xml_text_escapes_and_round_trips():
    raw = "a<b>&c \x00\x07\x1f\ud800￾ tab\t lf\n cr\r _x0041_ ☃ 😀"
    text = xml_text(raw)
    assert "\x00" not in text and "\ud800" not in text and "\r" not in text
    assert "_x0000__x0007__x001F_" in text and "_x005F_x0041_" in text and "&#13;" in text
    parsed = ET.fromstring(f"<v>{text}</v>").text
    assert unescape_office(parsed) == raw
    assert xml_text('q"\n', attribute=True) == "q&quot;&#10;"


def test_names_letters_and_sheet_names():
    assert [column_letter(i) for i in (0, 25, 26, 51, 52, 701, 702, 16383)] == \
        ["A", "Z", "AA", "AZ", "BA", "ZZ", "AAA", "XFD"]
    assert sheet_name("a/b:c*d?[e]\\f") == "a_b_c_d__e__f"
    assert len(sheet_name("x" * 50)) == 31 and sheet_name("x" * 50, 2).endswith("_2")
    assert len(sheet_name("x" * 50, 2)) == 31 and sheet_name("'") == "data"
    assert is_xml_name("order_id") and is_xml_name("a.b-c")
    assert not any(is_xml_name(n) for n in ("1st", "my field", "xmlThing", "", "a:b", "é"[0:0]))


# ---------------------------------------------------------------- XLSX

SCHEMA = {"schema_id": "shop", "entities": [ENTITY], "relationships": []}


def book(rows, schema=SCHEMA):
    return {schema["entities"][0]["name"]: rows} if len(schema["entities"]) == 1 else rows


def read_sheet(path: Path, n: int = 1):
    """Standard-library reader: list of {ref: (type, style, text)} per row."""
    ns = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
    with zipfile.ZipFile(path) as zf:
        root = ET.fromstring(zf.read(f"xl/worksheets/sheet{n}.xml"))
    rows = []
    for r in root.iterfind(".//m:row", ns):
        cells = {}
        for c in r.iterfind("m:c", ns):
            t = c.get("t", "n")
            text = c.findtext("m:is/m:t", namespaces=ns) if t == "inlineStr" else c.findtext("m:v", namespaces=ns)
            cells[c.get("r")] = (t, c.get("s"), text)
        rows.append(cells)
    return rows


def test_xlsx_cells_and_types(tmp_path):
    p = tmp_path / "e.xlsx"
    info = write_xlsx(p, SCHEMA, book([row(1), row(2, loc=None, tags=[], note=None, amount=Decimal("5"))]))
    assert info["format"] == "xlsx" and info["records"] == 2 and info["entity"] == "events"
    assert info["unknown_keys"] == [] and "notes" not in info
    header, r1, r2 = read_sheet(p)
    assert [v[2] for v in header.values()] == ["event_id", "qty", "amount", "active", "day", "at",
                                              "loc.city", "loc.geo.lat", "tags", "note"]
    assert r1["A2"] == ("inlineStr", None, "E1") and r1["B2"] == ("n", None, "3")
    assert r1["C2"] == ("n", None, "9.9")                                 # plain number, as in the samples
    assert r1["D2"] == ("b", None, "1")
    assert r1["E2"] == ("n", "1", "46361")                                # Excel date 2026-12-05, yyyy-mm-dd
    assert r1["F2"][1] == "2" and float(r1["F2"][2]) == pytest.approx(46361 + 10.5 / 24)
    assert r1["H2"] == ("n", None, "12.34") and r1["I2"][2] == "A;B"
    assert "G3" not in r2 and "H3" not in r2 and "J3" not in r2        # null object, null text -> empty
    assert r2["I3"][2] == "" and r2["C3"][2] == "5"


def test_xlsx_one_workbook_sheet_per_entity_parents_first(tmp_path):
    schema = {"schema_id": "retail", "entities": [
        {"name": "orders", "fields": [{"name": "id", "type": "integer"}, {"name": "cid", "type": "integer"}]},
        {"name": "customers", "fields": [{"name": "cid", "type": "integer"}]}],
        "relationships": [{"parent": "customers", "child": "orders"}]}
    info = write_xlsx(tmp_path / "r.xlsx", schema, {"customers": [{"cid": 1}, {"cid": 2}],
                                                    "orders": [{"id": 9, "cid": 1, "zz": 0}]})
    assert info["entity"] == "all (one sheet per entity)" and info["records"] == 3
    assert info["unknown_keys"] == ["orders.zz"]
    with zipfile.ZipFile(tmp_path / "r.xlsx") as zf:
        wb = zf.read("xl/workbook.xml").decode()
    assert wb.index('name="customers"') < wb.index('name="orders"')
    assert len(read_sheet(tmp_path / "r.xlsx", 1)) == 3 and len(read_sheet(tmp_path / "r.xlsx", 2)) == 2


def test_xlsx_dates_from_text_and_bad_dates(tmp_path):
    p = tmp_path / "d.xlsx"
    rows = [row(1, day="2026-12-05", at="2026-12-05T10:30:00Z"),     # ISO text in a date column -> real date
            row(2, day="2026-02-30", at="5 Dec 2026"),               # MALFORMED_DATE -> stays text
            row(3, day=date(1899, 1, 1), at=datetime(1900, 2, 28)),  # before Excel's safe calendar -> text
            row(4, at=datetime(2026, 12, 5, 16, 0, tzinfo=timezone(timedelta(hours=5, minutes=30)))),
            row(5, note="2026-12-05")]                                 # a date-looking value in a text column
    write_xlsx(p, SCHEMA, book(rows))
    s = {ref: v for r in read_sheet(p)[1:] for ref, v in r.items()}
    assert s["E2"] == ("n", "1", "46361") and s["F2"][1] == "2"
    assert s["E3"] == ("inlineStr", None, "2026-02-30") and s["F3"] == ("inlineStr", None, "5 Dec 2026")
    assert s["E4"] == ("inlineStr", None, "1899-01-01") and s["F4"][0] == "inlineStr"
    assert float(s["F5"][2]) == pytest.approx(46361 + 10.5 / 24)       # +05:30 converted to UTC 10:30
    assert s["J6"] == ("inlineStr", None, "2026-12-05")


def test_xlsx_keeps_defects_and_odd_values(tmp_path):
    p = tmp_path / "d.xlsx"
    rows = [
        row(1, qty="abc"),                              # wrong type stays text
        row(2, amount=Decimal("9.999")),                # wrong scale: the number keeps every digit
        row(3, qty=12345678901234567890),               # too big for an exact Excel number -> text
        row(4, amount=Decimal("1.23456789012345678")),  # too many digits -> text
        row(5, note="=HYPERLINK(\"http://x\")"),        # formula-looking text stays text
        row(6, note="bell\x07 nul\x00 cr\r end"),       # control characters kept
        row(7, loc="flat"),                             # WRONG_NESTING -> raw value in first leaf
        row(8, qty=float("nan"), extra_key=1),          # nan -> text; unknown key reported
        row(9, tags=[{"x": 1}, None, 2]),               # mixed array items
        {k: v for k, v in row(10).items() if k != "qty"},   # missing -> empty
        row(11, qty="3.5"),                             # P02's planted INVALID_TYPE: text, like the sample
    ]
    info = write_xlsx(p, SCHEMA, book(rows))
    assert info["unknown_keys"] == ["extra_key"]
    s = {ref: v for r in read_sheet(p)[1:] for ref, v in r.items()}
    assert s["B2"] == ("inlineStr", None, "abc") and s["C3"] == ("n", None, "9.999")
    assert s["B4"] == ("inlineStr", None, "12345678901234567890")
    assert s["C5"] == ("inlineStr", None, "1.23456789012345678")
    assert s["J6"][0] == "inlineStr" and s["J6"][2].startswith("=HYPERLINK")
    assert unescape_office(s["J7"][2]) == "bell\x07 nul\x00 cr\r end"
    assert s["G8"][2] == "flat" and s["B9"] == ("inlineStr", None, "nan")
    assert s["I10"][2] == '{"x": 1};;2' and "B11" not in s and s["B12"] == ("inlineStr", None, "3.5")


def test_xlsx_opens_in_openpyxl(tmp_path):
    openpyxl = pytest.importorskip("openpyxl")
    p = tmp_path / "o.xlsx"
    write_xlsx(p, SCHEMA, book([row(1), row(2, qty="abc", note="=1+1", amount=Decimal("0.50"))]))
    ws = openpyxl.load_workbook(p)["events"]
    values = list(ws.iter_rows(values_only=True))
    assert values[0][:3] == ("event_id", "qty", "amount")
    assert values[1][:6] == ("E1", 3, 9.9, True, datetime(2026, 12, 5), datetime(2026, 12, 5, 10, 30))
    assert values[2][1] == "abc" and values[2][9] == "=1+1" and values[2][2] == 0.5
    assert ws["E2"].number_format == "yyyy-mm-dd" and ws["F2"].number_format == "yyyy-mm-dd h:mm:ss"
    assert ws["J3"].data_type == "s" and ws.freeze_panes is None


def test_xlsx_empty_rollover_and_long_names(tmp_path, monkeypatch):
    p = tmp_path / "e.xlsx"
    info = write_xlsx(p, SCHEMA, book([]))
    assert info["records"] == 0 and len(read_sheet(p)) == 1          # header only
    assert write_xlsx(tmp_path / "n.xlsx", {"entities": []}, {})["records"] == 0
    monkeypatch.setattr(xlsx_mod, "MAX_ROWS", 3)                      # 2 data rows per sheet
    p2 = tmp_path / "r.xlsx"
    info = write_xlsx(p2, SCHEMA, book([row(i) for i in range(5)]))
    assert info["records"] == 5 and "events (3 sheets)" in info["notes"][0]
    assert [len(read_sheet(p2, n)) for n in (1, 2, 3)] == [3, 3, 2]   # header repeated on each sheet
    long = {"entities": [{"name": "x" * 40 + "A", "fields": [{"name": "a"}]},
                         {"name": "x" * 40 + "B", "fields": [{"name": "a"}]}]}
    write_xlsx(tmp_path / "l.xlsx", long, {})
    openpyxl = pytest.importorskip("openpyxl")
    assert openpyxl.load_workbook(p2).sheetnames == ["events", "events_2", "events_3"]
    names = openpyxl.load_workbook(tmp_path / "l.xlsx").sheetnames
    assert len(set(names)) == 2 and all(len(n) <= 31 for n in names)


def test_xlsx_long_cell_kept_and_noted(tmp_path):
    info = write_xlsx(tmp_path / "l.xlsx", SCHEMA, book([row(1, note="x" * 40_000)]))
    assert "32767" in info["notes"][0] and "J2" in info["notes"][0]
    assert len(read_sheet(tmp_path / "l.xlsx")[1]["J2"][2]) == 40_000


def test_xlsx_deterministic(tmp_path):
    a = write_xlsx(tmp_path / "a.xlsx", SCHEMA, book([row(i) for i in range(30)]))
    b = write_xlsx(tmp_path / "b.xlsx", SCHEMA, book([row(i) for i in range(30)]))
    assert a["sha256"] == b["sha256"]
    with zipfile.ZipFile(tmp_path / "a.xlsx") as zf:
        assert {i.date_time for i in zf.infolist()} == {(2026, 1, 1, 0, 0, 0)}
        assert zf.testzip() is None
    assert not (tmp_path / "a.xlsx.tmp").exists()


def test_workbook_names():
    assert workbook_name({"schema_id": "retail_orders", "entities": [{"name": "a"}, {"name": "b"}]}) == "retail_orders"
    assert workbook_name({"schema_id": "event_registration", "entities": [{"name": "registrations"}]}) == "registrations"
    assert workbook_name({"entities": []}) == "data"


# ---------------------------------------------------------------- XML

def parse(path: Path):
    return ET.parse(path).getroot()


XSI_NIL = "nil"


def test_xml_structure_and_values(tmp_path):
    p = tmp_path / "e.xml"
    info = write_xml(p, ENTITY, [row(1), row(2, note=None, tags=[], loc={"city": "X"})])
    assert info["format"] == "xml" and info["records"] == 2
    root = parse(p)
    assert root.tag == "dataset" and root.get("entity") == "events" and root.get("records") == "2" and len(root) == 2
    r1, r2 = root
    assert [c.tag for c in r1] == ["event_id", "qty", "amount", "active", "day", "at", "loc", "tags", "note"]
    assert r1.findtext("amount") == "9.90" and r1.findtext("active") == "true"
    assert r1.findtext("at") == "2026-12-05T10:30:00Z" and r1.findtext("loc/geo/lat") == "12.3400"
    assert [i.text for i in r1.find("tags")] == ["A", "B"]
    assert r2.find("note").get(XSI_NIL) == "true" and len(r2.find("tags")) == 0
    assert r2.find("loc/geo") is None                                 # missing nested key -> absent
    assert p.read_text().startswith('<?xml version="1.0" encoding="UTF-8"?>\n<dataset entity="events" records="2">')
    assert '<note nil="true"/>' in p.read_text() and not list(tmp_path.glob(".*.part"))


def test_xml_defects_and_odd_keys(tmp_path):
    p = tmp_path / "d.xml"
    rows = [
        {k: v for k, v in row(1).items() if k != "qty"},       # missing -> no element
        row(2, qty="abc", note=""),                            # wrong type kept; empty string != null
        row(3, **{"1st col": "a", "my key": "b", "xmlns": "c"}),  # invalid names -> <field name=...>
        row(4, tags=[None, {"k": [1, 2]}, [3]], loc="flat"),   # mixed items, wrong nesting
        row(5, note="<b>&amp; \x00 \r ☃ 😀 _x0041_"),           # escaping round trip
    ]
    write_xml(p, ENTITY, rows)
    r1, r2, r3, r4, r5 = parse(p)
    assert r1.find("qty") is None
    assert r2.findtext("qty") == "abc" and r2.find("note").text is None and r2.find("note").get(XSI_NIL) is None
    fields = {f.get("name"): f.text for f in r3.iterfind("field")}
    assert fields == {"1st col": "a", "my key": "b", "xmlns": "c"}
    items = list(r4.find("tags"))
    assert items[0].get(XSI_NIL) == "true" and items[1].find("k")[1].text == "2" and items[2][0].text == "3"
    assert r4.findtext("loc") == "flat"
    assert unescape_office(r5.findtext("note")) == "<b>&amp; \x00 \r ☃ 😀 _x0041_"


def test_xml_empty_and_deterministic(tmp_path):
    info = write_xml(tmp_path / "e.xml", ENTITY, [])
    assert info["records"] == 0 and len(parse(tmp_path / "e.xml")) == 0
    assert parse(tmp_path / "e.xml").get("records") == "0"
    a = write_xml(tmp_path / "a.xml", ENTITY, [row(i) for i in range(20)])
    b = write_xml(tmp_path / "b.xml", ENTITY, [row(i) for i in range(20)])
    assert a["sha256"] == b["sha256"] and a["bytes"] == (tmp_path / "a.xml").stat().st_size


def test_entity_name_needing_escape(tmp_path):
    ent = dict(ENTITY, name='a"b<c')
    write_xml(tmp_path / "n.xml", ent, [row(1)])
    assert parse(tmp_path / "n.xml").get("entity") == 'a"b<c'
    write_xlsx(tmp_path / "n.xlsx", {"entities": [ent]}, {ent["name"]: [row(1)]})
    with zipfile.ZipFile(tmp_path / "n.xlsx") as zf:
        ET.fromstring(zf.read("xl/workbook.xml"))                 # still well-formed


# ---------------------------------------------------------------- registry, runner, all schemas

def test_registered_and_dispatch(tmp_path):
    assert SCHEMA_WRITERS["xlsx"] is write_xlsx and ENTITY_WRITERS["xml"] is write_xml and "xlsx" not in ENTITY_WRITERS
    assert write_entity("xml", tmp_path / "x.xml", ENTITY, [row()])["records"] == 1


def test_runner_writes_xlsx_and_xml(tmp_path):
    schema = {"schema_id": "s", "entities": [ENTITY], "relationships": []}
    res = run(schema, {"seed": 2, "volume": {"events": 25}, "outputs": {"formats": ["xlsx", "xml"]}}, tmp_path / "p")
    data = res.pack_root / "output/data"
    assert (data / "xlsx/events.xlsx").exists() and (data / "xml/events.xml").exists()   # one entity: its name
    assert res.manifest["record_counts"] == {"events": 25} and res.skipped_formats == []
    again = run(schema, {"seed": 2, "volume": {"events": 25}, "outputs": {"formats": ["xlsx", "xml"]}}, tmp_path / "q")
    assert again.manifest["fingerprint"] == res.manifest["fingerprint"]


@pytest.mark.parametrize("schema_file", SCHEMA_FILES, ids=lambda p: Path(p).name)
def test_every_known_schema_xlsx_xml(tmp_path, schema_file):
    schema = json.loads(Path(schema_file).read_text())
    res = run(schema, {"seed": 1, "volume": {e["name"]: 15 for e in schema["entities"]},
                       "outputs": {"formats": ["xlsx", "xml"]}}, tmp_path / "p")
    for f in res.files:
        if f["format"] == "xml":
            assert len(parse(Path(f["path"]))) == 15
        elif f["format"] == "xlsx":
            n = len(schema["entities"])
            assert all(len(read_sheet(Path(f["path"]), i)) == 16 for i in range(1, n + 1))
            openpyxl = pytest.importorskip("openpyxl")
            assert [ws.max_row for ws in openpyxl.load_workbook(f["path"]).worksheets] == [16] * n

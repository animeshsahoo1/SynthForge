"""Our writers reproduce the organisers' sample packs from the samples' own data.

XML and SQL INSERT (P01): byte for byte. XLSX (P01, P02, P05): cell for cell (value, cell type and number
format, sheet names and order, file name); the bytes differ only because the samples were made by another
Excel library. Runs when SYNTHFORGE_SAMPLES points at the organisers' sample data (or code/test/fixtures).
"""

from __future__ import annotations

import json
import os
from decimal import Decimal
from pathlib import Path

import pytest

from synthforge.writers import schema_file_stem, sha256_file, write_entity, write_sql, write_xlsx


def _root() -> Path | None:
    bases = [Path(__file__).resolve().parents[1] / "fixtures"]
    if os.environ.get("SYNTHFORGE_SAMPLES"):
        bases.insert(0, Path(os.environ["SYNTHFORGE_SAMPLES"]))
    for base in bases:
        hits = sorted(base.glob("**/03_sample_packs"))
        if hits:
            return hits[0].parent
    return None


ROOT = _root()
pytestmark = pytest.mark.skipif(ROOT is None, reason="organisers' sample data not available")

PACKS = {"P01": ("P01_retail_orders_valid", "relational_etl/retail_orders.canonical.json"),
         "P02": ("P02_retail_orders_mixed_quality", "relational_etl/retail_orders.canonical.json"),
         "P05": ("P05_event_registration_boundary", "web_form/event_registration.canonical.json")}


def load(pack: str, quantize: bool):
    folder, schema_file = PACKS[pack]
    schema = json.loads((ROOT / "01_schemas" / schema_file).read_text())
    data = ROOT / "03_sample_packs" / folder / "output" / "data"
    rows = {}
    for e in schema["entities"]:
        src = data / "json" / f"{e['name']}.json"
        recs = json.loads(src.read_text(), parse_float=Decimal)
        if quantize:   # JSON drops trailing zeros (83.3); text formats show the field's scale (83.30)
            scales = {f["name"]: f.get("scale", 2) for f in e["fields"] if f["type"] == "decimal"}
            for r in recs:
                for k, s in scales.items():
                    if isinstance(r.get(k), Decimal):
                        r[k] = r[k].quantize(Decimal(1).scaleb(-s))
        rows[e["name"]] = recs
    return schema, rows, data


def test_p01_xml_byte_for_byte(tmp_path):
    schema, rows, data = load("P01", quantize=True)
    for e in schema["entities"]:
        info = write_entity("xml", tmp_path / f"{e['name']}.xml", e, rows[e["name"]])
        assert info["sha256"] == sha256_file(data / "xml" / f"{e['name']}.xml"), e["name"]


def test_p01_sql_insert_byte_for_byte(tmp_path):
    schema, rows, data = load("P01", quantize=True)
    name = schema_file_stem("sql_insert", schema) + ".sql"
    assert name == "retail_orders_inserts.sql"
    info = write_sql(tmp_path / name, schema, rows)
    assert info["sha256"] == sha256_file(data / "sql_insert" / name)
    assert info["records"] == 362 and info["entity"] == "all"


@pytest.mark.parametrize("pack", ["P01", "P02", "P05"])
def test_xlsx_cell_for_cell(tmp_path, pack):
    openpyxl = pytest.importorskip("openpyxl")
    schema, rows, data = load(pack, quantize=False)
    name = schema_file_stem("xlsx", schema) + ".xlsx"
    ref_path = data / "xlsx" / name
    assert ref_path.exists(), f"sample has no {name}: naming differs"
    info = write_xlsx(tmp_path / name, schema, rows)
    ours, ref = openpyxl.load_workbook(tmp_path / name), openpyxl.load_workbook(ref_path)
    assert ours.sheetnames == ref.sheetnames
    for ws in ref.worksheets:
        mine = ours[ws.title]
        assert (mine.max_row, mine.max_column) == (ws.max_row, ws.max_column), ws.title
        for ref_row, my_row in zip(ws.iter_rows(), mine.iter_rows()):
            for a, b in zip(ref_row, my_row):
                assert (b.value, b.data_type) == (a.value, a.data_type), (ws.title, a.coordinate)
                if a.data_type == "d":
                    assert b.number_format == a.number_format, (ws.title, a.coordinate)
    expected_entity = "all (one sheet per entity)" if len(schema["entities"]) > 1 else schema["entities"][0]["name"]
    assert info["entity"] == expected_entity

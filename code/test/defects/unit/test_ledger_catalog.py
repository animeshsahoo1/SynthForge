from decimal import Decimal

import pytest

from synthforge.defects.adapters.schema import Entity, Field
from synthforge.defects.catalog import load_catalog
from synthforge.defects.defects import Defect, get, register
from synthforge.defects.ledger import format_value, read_ledger, record_ref, write_ledger
from packs_util import P01, P02, P03, P04, P05, SAMPLE, pack_dir


def test_catalog_has_22_entries_in_three_classes():
    catalog = load_catalog(SAMPLE / "02_generation_config" / "defect_catalog.json")
    classes = [e.case_class for e in catalog.values()]
    assert (len(catalog), classes.count("bad"), classes.count("anomaly"), classes.count("boundary_valid")) == (22, 17, 4, 1)


@pytest.mark.parametrize("pack", [P01, P02, P03, P04, P05])
def test_sample_ledgers_round_trip_byte_identical(pack, tmp_path):
    source = pack_dir(pack) / "output" / "anomaly_ledger.csv"
    write_ledger(tmp_path / "ledger.csv", read_ledger(source))
    assert (tmp_path / "ledger.csv").read_bytes() == source.read_bytes().replace(b"\r\n", b"\n")


def test_value_formatting():
    assert format_value(None) == "<null>"
    assert format_value(True) == "true"
    assert format_value(Decimal("1.5"), Field("p", "decimal", scale=2)) == "1.50"
    assert format_value(["S1", "S2"]) == '["S1", "S2"]'
    assert record_ref({"a": "x", "b": 3}, Entity("t", ["a", "b"], [])) == "x|3"


def test_registry():
    class Custom(Defect):
        defect_id = "CUSTOM_TEST"

    register(Custom)
    assert isinstance(get("CUSTOM_TEST"), Custom)
    with pytest.raises(KeyError, match="no implementation"):
        get("NOPE")

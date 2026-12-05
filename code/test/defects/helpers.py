import copy

from synthforge.defects.adapters.config import parse_config
from synthforge.defects.catalog import load_catalog
from synthforge.defects.defects.base import Context
from packs_util import SAMPLE, clean_rows, pack_config, pack_schema


def catalog():
    return load_catalog(SAMPLE / "02_generation_config" / "defect_catalog.json")


def context(pack, rows=None, **overrides):
    raw = copy.deepcopy(pack_config(pack).raw)
    raw.update(overrides)
    rows = clean_rows(pack) if rows is None else rows
    return Context(pack_schema(pack), parse_config(raw), catalog(), rows, {k: list(v) for k, v in rows.items()})

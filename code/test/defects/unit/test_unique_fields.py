"""Bad values on unique and key fields: no two rows get the same one, so the ledger's one check per row holds."""
from collections import Counter

import pytest

from synthforge.defects import engine
from synthforge.defects.adapters.config import parse_config
from helpers import catalog
from oracle import findings
from packs_util import P01, clean_rows, pack_schema, profile

# (defect, entity, unique field, params). customer_no is a unique integer, email a unique text, sku a primary key.
CASES = [
    ("INVALID_TYPE", "customers", "customer_no", {}),
    ("INVALID_TYPE", "customers", "email", {}),
    ("OUT_OF_RANGE", "customers", "customer_no", {"mode": "just_outside"}),
    ("OUT_OF_RANGE", "customers", "customer_no", {}),
    ("EXCESSIVE_LENGTH", "customers", "email", {}),
    ("EXCESSIVE_LENGTH", "products", "sku", {"extra": 1}),
    ("VALUE_OUTLIER", "customers", "customer_no", {"min": 900000, "max": 999999}),
    ("BOUNDARY_VALUE", "customers", "customer_no", {"side": "max"}),
    ("NULL_VALUE", "customers", "email", {}),
]


def run(defect, entity, field, params, count=5, seed=4):
    schema, rows = pack_schema(P01), clean_rows(P01)
    rule = {"id": "D1", "defect_id": defect, "target": {"entity": entity, "field": field}, "count": count, "params": params}
    key = "boundary_cases" if defect == "BOUNDARY_VALUE" else "defects"
    raw = {"config_id": "u", "seed": seed, "profile": "custom", "defects": [], "boundary_cases": [], key: [rule]}
    if defect == "BOUNDARY_VALUE":
        raw[key] = [{"id": "D1", "target": rule["target"], "params": params}]
    config = parse_config(raw)
    plan = engine.make_plan(schema, config, catalog(), rows, profile("custom"))
    return schema, engine.inject(schema, config, catalog(), rows, plan)


@pytest.mark.parametrize("defect,entity,field,params", CASES, ids=[f"{c[0]}-{c[2]}-{c[3] or 'default'}" for c in CASES])
@pytest.mark.parametrize("seed", [4, 5, 6])
def test_injected_values_on_a_unique_field_are_distinct_and_reconcile(defect, entity, field, params, seed):
    """Five rows of a unique field get five different bad values, and the checker finds exactly what the ledger says."""
    schema, result = run(defect, entity, field, params, seed=seed)
    touched = [int(e.record_position) - 1 for e in result.ledger]
    values = [result.rows[entity][i][field] for i in touched if result.rows[entity][i].get(field) is not None]
    assert len(values) == len(set(map(str, values))), f"repeated values: {Counter(map(str, values)).most_common(2)}"
    want = Counter((e.entity, int(e.record_position) - 1, e.expected_check) for e in result.ledger
                   if e.expected_check not in ("none", "outlier"))
    assert Counter(findings(schema, result.rows)) == want


# ---- row tags after injection --------------------------------------------------------------------------------------

def test_tags_stay_true_after_duplicates_and_removals():
    """Rows from the generator carry _row_id and _position. After injection every _position is the row's real place and
    no two rows share an _row_id (a copy made by a duplicate defect gets its own)."""
    from synthforge.defects.adapters import native
    from packs_util import P02, pack_config
    if not native.NATIVE:
        pytest.skip("the tags exist only on generator-shaped rows")
    schema, config, rows = pack_schema(P02), pack_config(P02), clean_rows(P02)
    result = engine.inject(schema, config, catalog(), rows, engine.make_plan(schema, config, catalog(), rows, profile(config.profile)))
    for entity, table in result.rows.items():
        assert [r["_position"] for r in table] == list(range(1, len(table) + 1)), entity
        ids = [r["_row_id"] for r in table]
        assert len(ids) == len(set(ids)), f"{entity}: repeated _row_id"
    assert any(e.defect_id in ("DUPLICATE_RECORD", "DUPLICATE_KEY") for e in result.ledger)  # the case really has copies

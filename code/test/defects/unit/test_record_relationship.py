from synthforge.defects import defects
from synthforge.defects.defects import record as _record, relationship as _relationship  # noqa: F401  (registers)
from synthforge.defects.defects.base import Planned
from synthforge.defects.ledger.positions import finalise
from synthforge.defects.planner.allocate import allocate
from helpers import context
from oracle import findings
from packs_util import P02, profile


def apply(ctx, planned):
    defect = defects.get(planned.defect_id)
    if planned.index is None:
        planned.index = next(i for i, r in enumerate(ctx.originals[planned.entity])
                             if defect.is_eligible(ctx, planned, r))
    return defect.apply(ctx, planned)


def test_duplicate_record_is_appended_and_reported_once():
    ctx = context(P02)
    entry, = apply(ctx, Planned("D04", "DUPLICATE_RECORD", "customers", index=3))
    assert ctx.rows["customers"][-1] == ctx.rows["customers"][3]
    assert findings(ctx.schema, ctx.rows) == [("customers", 40, "duplicate_record")]
    assert entry.notes == "exact copy appended at end of entity"


def test_duplicate_key_differs_in_a_non_key_field():
    ctx = context(P02)
    entry, = apply(ctx, Planned("D19", "DUPLICATE_KEY", "order_items", index=5))
    assert "quantity changed" in entry.notes
    assert findings(ctx.schema, ctx.rows) == [("order_items", 193, "primary_key_unique")]


def test_broken_foreign_keys():
    for entity, field, relationship in (("orders", "customer_id", "REL3"), ("order_items", "sku", "REL5")):
        ctx = context(P02)
        planned = Planned("B", "BROKEN_FOREIGN_KEY", entity, field=field, relationship=relationship)
        entry, = apply(ctx, planned)
        assert entry.original_value != entry.injected_value
        assert findings(ctx.schema, ctx.rows) == [(entity, planned.index, "referential_integrity")]


def test_orphan_logs_parent_and_children_with_final_positions():
    ctx = context(P02)
    allocation = allocate(ctx.schema, ctx.config, profile("mixed_quality"), ctx.catalog, ctx.rows).by_id("D10")
    entries = apply(ctx, Planned("D10", "ORPHAN_RECORD", "customers", index=allocation.parents[0],
                                 relationship="REL3"))
    entries = finalise(entries, ctx.rows, ctx.schema, ctx.config, "P02")
    assert [e.expected_check for e in entries] == ["none", "referential_integrity", "referential_integrity"]
    assert entries[0].record_position == "" and entries[0].ledger_id == "L0001"
    assert len(ctx.rows["customers"]) == 39
    found = findings(ctx.schema, ctx.rows)
    assert found == [("orders", int(e.record_position) - 1, "referential_integrity") for e in entries[1:]]

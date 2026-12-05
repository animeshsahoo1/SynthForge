import pytest

from synthforge.defects.apply import run
from synthforge.defects import defects
from synthforge.defects.defects import rule as _rule, value as _value  # noqa: F401  (registers)
from synthforge.defects.defects.base import Planned
from helpers import context
from oracle import findings
from packs_util import P02, P05

CASES = [(P02, "order_items", "R01"), (P02, "orders", "R02"), (P02, "orders", "R03"), (P02, "orders", "R04"),
         (P05, "registrations", "R01"), (P05, "registrations", "R02"), (P05, "registrations", "R03")]


@pytest.mark.parametrize("pack,entity,rule", CASES)
def test_each_rule_violation_fails_only_that_rule(pack, entity, rule):
    ctx = context(pack)
    planned = Planned("T", "INCONSISTENT_FIELD_COMBINATION", entity, rule=rule)
    defect = defects.get(planned.defect_id)
    for index, row in enumerate(ctx.originals[entity]):
        planned.index = index
        if defect.is_eligible(ctx, planned, row):
            break
    entry, = defect.apply(ctx, planned)
    assert entry.expected_check == f"rule:{rule}"
    assert findings(ctx.schema, ctx.rows) == [(entity, planned.index, f"rule:{rule}")]


def test_anomaly_recalculates_line_and_order_totals():
    ctx = context(P02)
    planned = Planned("A01", "VALUE_OUTLIER", "order_items", index=0, field="quantity",
                      params={"min": 18, "max": 20})
    entry, = run(ctx, [planned])
    assert "line_total" in entry.notes and "total_amount of orders" in entry.notes
    assert findings(ctx.schema, ctx.rows) == []

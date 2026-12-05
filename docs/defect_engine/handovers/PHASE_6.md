# Phase 6 · Rule defects and apply order: handover

| | |
|---|---|
| **Status** | done |
| **Date** | 2026-12-05 |
| **Test command** | `python -m pytest -q -p no:cacheprovider` |
| **Test result** | 70 passed |

## Built
- `defects/rule/inconsistent.py`: INCONSISTENT_FIELD_COMBINATION through the rules stand-in
- `apply.py`: boundary and anomalies, then recalculation (line and parent totals), then bad defects

## Verified against the samples
- P02 R01 to R04 and P05 R01 to R03 each fail only their rule
- Outlier recalculates `line_total` and the order's `total_amount`, noted in the ledger

## Decisions and deviations
- Apply order lives in `apply.py` (PLAN said `engine/order.py`; `engine.py` is the entry module)
- `conditional_required` is broken by emptying the field only, never by inventing a value
- Rule edges for P05 (BV05, BV07) were done in phase 4

## To continue from here
1. Phase 7: `engine.py`, `scripts/run_pack.py`, `tests/packs/`

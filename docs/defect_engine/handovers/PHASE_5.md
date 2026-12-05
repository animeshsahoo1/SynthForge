# Phase 5 · Record and relationship defects, final positions: handover

| | |
|---|---|
| **Status** | done |
| **Date** | 2026-12-05 |
| **Test command** | `python -m pytest -q -p no:cacheprovider` |
| **Test result** | 62 passed |

## Built
- `defects/record/duplicates.py`: DUPLICATE_RECORD, DUPLICATE_KEY
- `defects/relationship/keys.py`: BROKEN_FOREIGN_KEY, ORPHAN_RECORD
- `ledger/positions.py`: final positions, ledger order and ids

## Verified against the samples
- Each defect on P01 rows produces exactly its check; orphan logs parent (`none`) plus children with post-removal positions

## Decisions and deviations
- A parent that is itself a line of a summed relationship is never removed (its own parent's total would break)
- The full P02 ledger count (38) is checked in phase 7, once rule defects exist
- A duplicate-key copy keeps stale derived values (as in the sample); validator must report only `primary_key_unique` (G18)

## To continue from here
1. Phase 6: `defects/rule/inconsistent.py`, `apply.py` (order and recalculation)

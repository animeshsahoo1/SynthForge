# Phase 3 · Planner row selection: handover

| | |
|---|---|
| **Status** | done |
| **Date** | 2026-12-05 |
| **Test command** | `python -m pytest -q -p no:cacheprovider` |
| **Test result** | 29 passed |

## Built
- `fields.py`: value parsing and which check a value fails
- `adapters/rules.py` (stand-in for person 4): `check`, `enforce`, `violate`, `edge` for all six rule types
- `planner/eligibility.py`, `locks.py`, `select.py`: structural eligibility, locks, ordering, shortfalls

## Verified against the samples
- P02: every allocated row planned once, D16 at positions 1 and 50, R02 order keeps its lines clean, same seed gives same plan

## Decisions and deviations
- `select` takes an `eligible` predicate; defect classes (phase 4 on) add the value-level test to the structural one
- Foreign keys of a summed relationship (`order_items.order_id`) are never broken: the parent total would fail too

## To continue from here
1. Phase 4: `defects/value/`, `tests/oracle.py`

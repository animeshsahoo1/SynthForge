# Phase 2 · Planner counts: handover

| | |
|---|---|
| **Status** | done |
| **Date** | 2026-12-05 |
| **Test command** | `python -m pytest -q -p no:cacheprovider` |
| **Test result** | 24 passed |

## Built
- `planner/precedence.py`: rule > field > entity > dataset > profile; `round_half_up` with `Decimal`
- `planner/allocate.py`: explicit rules first, largest remainder, orphan parent choice, boundary cases, batch targets, shortfalls, per-entity summary

## Verified against the samples
- P02 and P05: `defect_allocation` and `quality_mix` match exactly
- P04: all 17 rules match; P03: all explicit `count` rules match

## Decisions and deviations
- Orphan rules prefer a parent with a typical child count (rounded mean). P02: 80 orders / 40 customers = 2, as in the sample
- Field and rule percentages are read from `quality_mix.fields["entity.field"]` and `quality_mix.rules["R01"]` (our assumption, gap G12)
- `allocate` needs the clean rows (for orphan child counts), not only row counts

## Known issues and open questions
- P03 batch rules: `how` text and the drift row count come in phase 10

## To continue from here
1. Phase 3: `adapters/rules.py`, `planner/eligibility.py`, `locks.py`, `select.py`

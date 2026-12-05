# Phase 4 · Value defects: handover

| | |
|---|---|
| **Status** | done |
| **Date** | 2026-12-05 |
| **Test command** | `python -m pytest -q -p no:cacheprovider` |
| **Test result** | 58 passed |

## Built
- `defects/value/`: `base.py`, `simple.py` (null, blank, missing, enum), `parse.py` (invalid type, malformed date), `limits.py` (range/array size, length, illegal characters), `valid.py` (outlier, boundary)
- `tests/oracle.py` (stand-in validator for tests), `tests/helpers.py`

## Verified against the samples
- Each bad value defect on a clean row produces exactly its expected check and nothing else
- All nine P05 boundary cases apply and pass every check
- Outliers land outside the IQR fence

## Decisions and deviations
- Files group related defects instead of one file per defect
- A value defect is eligible only if a suitable value can actually be built (`new_value`)
- Outlier without a configured range: picked from the upper half between the fence and the field maximum
- Date/timestamp INVALID_TYPE variants (not in the catalog): `not-a-date`, `not-a-timestamp`
- Outlier and boundary do not work on dotted (nested) fields yet

## To continue from here
1. Phase 5: `defects/record/`, `defects/relationship/`, `ledger/positions.py`

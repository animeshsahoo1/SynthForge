# Phase 14: boundary pairs

**Done on** branch `arpit/webform`.

- `planner/pairs.py`: for each limit, the value on it and the value just outside it; setting `boundary_pairs`.
- Rule edges just outside (`adapters/rules.py` `violate(just_outside=)`), "must be empty" breaks (`defects/rule/inconsistent.py`),
  over-long email and URL (`planner/eligibility.py`).
- `engine.py` plans pairs when the config names no defects; `report["pairs"]`; ledger notes link the two sides.
- Tests: `unit/test_pairs.py`.

## Limits
No failing side where the catalog has no way to build one (too short, except blank) or where an empty list cannot be told
from a missing value in CSV and XLSX. About 45 rows cover every limit of the registration form.

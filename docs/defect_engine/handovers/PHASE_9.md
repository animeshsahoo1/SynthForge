# Phase 9 · API provider: handover

| | |
|---|---|
| **Status** | done |
| **Date** | 2026-12-05 |
| **Test command** | `python -m pytest -q -p no:cacheprovider` |
| **Test result** | 157 passed |

## Built
- `providers/api.py`: `layout(schema, config)` (bodies needed) and `run(...)` returning cases, ledger, shortfalls
- `adapters/api_rows.py` (stand-in for person 1): clean P04 bodies rebuilt from its files and ledger
- `scripts/run_pack.py P04` writes `anomaly_ledger.csv` and `cases.json`

## Verified against the samples
- P04: 17 ledger rows match by rule, defect, entity, field and check; every case's class, status, errors and rule ids match `expected_validation_outcomes.csv`; same case ids
- Seeds 1 to 5: each body fails exactly its expected errors (test oracle)

## Decisions and deviations
- Singles, batch items and response cases are planned separately, each with its own seed stream
- Primary keys are no longer protected unless another table points at them (needed for P04 R01); outliers and boundaries still avoid them
- Request files, response bodies for the invalid cases (422 lists, 207 batch) are person 3's and 4's to write from `cases`

## Known issues and open questions
- A profile-only API config (no `defects[]`) injects nothing
- Record and relationship defects are not allowed in API mode

## To continue from here
1. Phase 10: `providers/pipeline.py`, `defects/batch/`

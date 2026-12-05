# Phase 7 · Engine and pack runs (ETL milestone): handover

| | |
|---|---|
| **Status** | done |
| **Date** | 2026-12-05 |
| **Test command** | `python -m pytest -q -p no:cacheprovider` |
| **Test result** | 86 passed |

## Built
- `engine.py`: `make_plan(schema, config, catalog, rows, profile)` and `inject(schema, config, catalog, rows, plan, pack_id)` returning rows, ledger, report
- `scripts/run_pack.py`: writes `out/<pack>/anomaly_ledger.csv`, `report.json`, `rows.json`
- `tests/packs/test_packs.py`

## Verified against the samples
- P01: nothing changed, header-only ledger
- P02: 38 ledger rows, 33 bad rows, 4 outliers; ledger shape, record counts, failures by check and quality mix match
- P05: 18 ledger rows, 9 bad, 9 boundary; same comparisons match
- P02 and P05 reconcile (0 missed, 0 unexplained, test oracle) for the config seed and seeds 1, 2, 3, 42
- Two runs are byte-identical; input rows are not modified

## Performance (scaled copies of P02 rows, this laptop)
- 134,426 rows, 13,899 ledger rows: plan 1.2 s, inject 1.1 s (was 94.7 s before indexing parent and key lookups)

## Decisions and deviations
- `make_plan` needs the clean rows and the profile, not only counts
- No separate dataset provider: dataset mode is what `engine.py` does; providers arrive with API and pipeline
- Whole entities are held in memory (gap G6, to agree with persons 1 and 3)

## Known issues and open questions
- "Reconciles" is against our test oracle, not person 4's validator
- Not run under Python 3.12 (local is 3.15; no python Docker image available locally)
- Orphan parent choice rescans the rows for every parent removed: slow only with very large orphan counts
- Batch defects and profile-only configs are not built (phases 8 and 10); they appear as shortfalls or nothing

## To continue from here
1. Phase 8: `planner/autotarget.py` for configs with a profile and no `defects[]`
2. Read the nine profiles in `02_generation_config/profiles/`

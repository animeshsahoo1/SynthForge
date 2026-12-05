# Phase 8 · Profiles and auto-targeting: handover

| | |
|---|---|
| **Status** | done for dataset mode |
| **Date** | 2026-12-05 |
| **Test command** | `python -m pytest -q -p no:cacheprovider` |
| **Test result** | 149 passed |

## Built
- `planner/autotarget.py`: profile `suggested_defects` to concrete rules when a config has no `defects[]` or `boundary_cases[]`
- `Defect.claim` hook so two boundary rows never take the same value of a unique field

## Verified against the samples
- All nine profiles on retail (P01 rows) and web form (P05 rows), seeds 11 to 13: reconcile with the test oracle

## Decisions and deviations
- One seeded target per suggested defect per entity; boundary values get every usable (field, side)
- Auto-targeting never puts a value defect on a foreign key: it would also fail referential integrity unless the validator reports the root cause only (the test oracle now does)
- Suggestions that fit nowhere are reported as shortfalls

## Known issues and open questions
- `sparse` (null rate) and `high_volume` volume hints belong to the generator and runner (persons 1 and 3)
- `schema_drift` in dataset mode is a shortfall; drift needs writers and validator agreement (G3)

## To continue from here
1. Phase 9: `providers/api.py`, P04 rows from its request files

# Phase 0 · Scaffold and stand-ins: handover

| | |
|---|---|
| **Status** | done |
| **Date** | 2026-12-05 |
| **Test command** | `python -m pytest -q -p no:cacheprovider` (from `defect_engine/`) |
| **Test result** | 6 passed |

## Built
- `adapters/rng.py`: `stream(seed, *parts)` from SHA-256
- `adapters/schema.py`: canonical JSON to dataclasses, dotted field lookup
- `adapters/config.py`: generation config, defect rules, boundary cases
- `adapters/rows.py`: pack CSV to typed rows; rebuilds P05 clean rows from its ledger
- `adapters/packs.py`: finds the sample packs (`SYNTHFORGE_SAMPLE_DIR` overrides)

## Verified against the samples
- All 5 pack schemas and configs and all 9 profiles load; P01 reads as 362 rows (193 order lines)

## Decisions and deviations
- G17 withdrawn: `event_date` is a field of every `registrations` row, so rules need no config context

## Known issues and open questions
- Local Python is 3.15; target is 3.12 (no newer syntax used)
- Rows from CSV cover dataset packs only; JSON rows for API and pipeline come in phases 9 and 10

## To continue from here
1. Phase 1: `catalog/`, `defects/base.py`, `defects/registry.py`, `ledger/`
2. Read `PLAN.md` phase 1 and the P02 `anomaly_ledger.csv`

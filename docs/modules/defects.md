# Module 2 · Planner, defects and anomaly ledger

**Owner:** person 2 · **Code:** `defects/` (engine), `planner/` (runner stages) · **Tests:** `code/test/defects/`, `code/test/contracts/`

## What it does
Takes clean records, the canonical schema, a generation config and the defect catalog. Decides how many records
get which defect, changes them, and writes the anomaly ledger: what was changed, where, and which check should catch it.

## How
1. **Plan.** Quality mix (rule over field over entity over dataset over profile) gives a row budget per entity.
   Explicit rules (count, percentage, record positions) come first; weighted rules share the rest. A config with
   only a profile gets targets from the profile's suggested defects.
2. **Select.** Eligibility depends on schema features, never on the mode name. Locks keep one defect per row.
3. **Apply.** Boundary and anomaly changes, then derived fields are recalculated, then bad defects.
4. **Record.** Every change is a ledger row. Anything not delivered is a shortfall with a reason.

## Record classes
good, bad, anomaly (valid but flagged), boundary_valid (at a limit, valid, not flagged).

## Modes
One set of defects. `providers/api.py` lays them over requests, batch items and response cases;
`providers/pipeline.py` over timed batches and adds batch defects (spike, gap, shift, re-delivery, late event,
schema drift, missing batch). Web forms use dataset mode.

## Determinism
All randomness comes from named streams derived from the seed. Reruns of the five sample configs are byte-identical.

## Adding a defect
Subclass `Defect` (or `ValueDefect`) and register it. Batch defects are functions listed in `defects/batch/stream.py`.

## How it is wired into the project

- **Code:** the engine is `synthforge.defects` (his package, moved as it was). `synthforge.planner` gives the runner its two
  stages: `make_plan(schema, config)` generates every table with module 1, applies the defects and keeps the result;
  `inject(schema, config, plan, entity, rows)` returns one entity's rows and its ledger rows, in the organisers' ledger columns.
  Both take plain dicts or typed models. Dataset (ETL) mode.
- **Data it needs:** the organisers' defect catalog and the nine profiles are bundled in `defects/data/`.
- **See it:** `cd code && python -m synthforge.planner ../samples/etl/config_defects.json` prints requested against generated,
  anything not delivered, and every ledger row (what changed, where, which check should catch it).
- **Evidence:** 189 engine tests; contract tests (`code/test/contracts/`) run the demo and the organisers' P02 answer key through
  the generator and the engine: every requested defect applied, untouched rows equal the generator's rows (apart from
  recalculated totals), no defect on a row the ledger does not name, same seed same bytes.

## Fixed while merging

- The engine read dates and timestamps only as ISO text; the generator's rows carry real `date` and `datetime` objects.
  Every date looked invalid, so the date rules (R03, R04) could not be broken (orders: 8 bad rows instead of 10). It now reads both.
- `OUT_OF_RANGE` with `mode: just_outside` gave every chosen row of a unique or key field the same value, so those rows also
  failed uniqueness (two causes for one ledger row). Such rows are now spread apart; other fields are unchanged.
- The ledger prints a real timestamp as `2026-07-18T10:00:00Z`, like the samples.

## Open items

- **Random stream:** `adapters/rng.py` is still the engine's own SHA-256 stream. Switching to `synthforge.rng.stream` (as the merge
  notes planned) makes three pipeline-mode tests fail (`test_profile_only_stream`, seed 7, profiles anomaly_rich, mixed_quality,
  negative: the ledger and the stream checker disagree on `timestamp_continuity` and `late_arrival`). The draws expose a
  reconciliation gap in the pipeline provider that needs looking at before the swap. Not an ETL path.
- **Pipeline and API modes** still read their clean events and payloads from the engine's stand-ins (`adapters/events.py`,
  `adapters/api_rows.py`); module 1 does not generate events or request bodies yet.
- **Ledger ids** (L0001...) come from the engine's order; the runner writes entity by entity, so ids in the file are not in order
  (still unique).
- **Memory:** whole tables are held in memory (fine to a few hundred thousand rows).
- **Validator contract test** ("every ledger row's expected check is reported by module 4's validator, and nothing else") waits for
  module 4's validator.


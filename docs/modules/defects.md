# Module note (draft): planner, defects and anomaly ledger

For `docs/modules/defects.md` at merge.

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

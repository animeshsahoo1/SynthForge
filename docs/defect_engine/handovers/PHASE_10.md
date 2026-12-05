# Phase 10 · Pipeline provider: handover

| | |
|---|---|
| **Status** | done |
| **Date** | 2026-12-05 |
| **Test command** | `python -m pytest -q -p no:cacheprovider` |
| **Test result** | 184 passed |

## Built
- `defects/batch/stream.py`: stream model; volume spike, timestamp gap, distribution shift, re-delivery, late event, missing batch
- `defects/batch/drift.py`: schema drift to the config's `to_schema`, or a derived next version for profile-only runs
- `providers/pipeline.py`: partitions, checkpoint log, ledger; shared value and rule defects on events
- `adapters/events.py` (stand-in for person 1): clean events and extra events for spikes
- `scripts/run_pack.py P03` writes partitions, `checkpoint_log.json`, `anomaly_ledger.csv`

## Verified against the samples
- P03: all ledger rows other than schema drift match the sample by rule, class, defect, field and check
- Drift covers every record from batch 10 on, with the sample's note text. Totals differ from the sample (99 ledger rows against 105, 95 bad rows against 101) because event volumes come from our generator, not theirs
- Config seed and seeds 1 to 4 reconcile with the test stream checker; six profile-only runs at seeds 5 to 7 reconcile (outlier flags excluded)

## Decisions and deviations
- Auto-targeting never puts a value defect on checkpoint, ingest time or schema version
- Profile-only runs need at least 8 batches for batch defects
- Rows touched by delivery defects or drift take no further defect
- The test stream checker detects drift of a distribution from batch medians: with heavy outlier injection, batch means moved enough to hide a 3x shift (tell person 4)

## Known issues and open questions
- Distribution shift supports numeric fields only
- Duplicate, key and orphan defects without `to_batch` are shortfalls in a stream
- Replay and checkpoint recovery behaviour belongs to the runner (person 3)

## To continue from here
1. Phase 11: merge preparation, then push

# Pipeline mode: what it is and how we build it

Requirement 13 of UC08. Reference pack: `docs/Data and FAQs/UC08_SynthForge_Sample_Data/.../03_sample_packs/P03_shipment_events_pipeline/` (input config, output files, `expected_results.json`).

## What it is

Real systems often receive data as a stream of small batches (for example one file per hour), not as one big file. A data pipeline reading those batches must process them in order, skip duplicates, notice a missing batch, and cope with a change in the file layout.

Pipeline mode generates a fake stream of batches with those problems built in, and records exactly which problems were planted. The idea is the same as the other modes: we create the test data and say what is wrong with it.

## Simple example

A courier company sends a file of parcel tracking events every hour. The generated output looks like this:

```
shipment_events/
  ingest_date=2026-11-24/
    hour=00/part-00000.jsonl     44 events
    hour=01/part-00000.jsonl     36 events
    hour=02/part-00000.jsonl     39 events
    hour=03/part-00000.jsonl     39 events
    hour=04/part-00000.jsonl     46 events
                                 (hour 05 is missing on purpose)
    hour=06/part-00000.jsonl     46 events
    ...
_checkpoints.jsonl               one line per delivered batch
```

Each hour is one **batch**. A **checkpoint** is the delivery log entry for a batch: its id, time window, record count and file. A pipeline uses checkpoints to remember how far it has processed. One line of `_checkpoints.jsonl`:

```json
{"checkpoint_id": "CP-000101", "stream": "shipment_events",
 "window_start": "2026-11-24T00:00:00Z", "window_end": "2026-11-24T01:00:00Z",
 "record_count": 44, "file": "shipment_events/ingest_date=2026-11-24/hour=00/part-00000.jsonl"}
```

Checkpoint ids are consecutive, so a missing batch shows up as a gap (CP-000105 is followed by CP-000107).

## Planted problems (from sample pack P03)

| Defect | What we do | What the tester's pipeline should notice |
|---|---|---|
| Missing batch | Do not write batch 5, skip its checkpoint id | Gap in checkpoint numbers |
| Duplicate record | Batch 4 re-sends 4 events from batches 0 to 2 | Same `event_id` seen twice |
| Late or out-of-order event | Batch 6 holds 5 events that happened 3 to 5 hours earlier | Ingest time far after event time |
| Volume spike | Batch 7 has 4 times the normal event count | Sudden traffic jump |
| Timestamp gap | Batch 8 has no events for its first 40 minutes | Silent period |
| Distribution shift | Batch 3 has `weight_kg` around 24 instead of 6 | Values drifting |
| Schema drift | From batch 10, `weight_kg` becomes `weight_grams` and a new field `temperature_c` appears | Records no longer match schema v1 |
| Ordinary row defects | Invalid enum, out-of-range weight, malformed date, missing key, inconsistent fields, illegal characters | Same checks as non-pipeline modes |

Each one is a ledger entry that names the batch and checkpoint it affects. The sample run: 12 batches planned, 11 delivered, 565 events, 105 expected findings, all found.

## How it works inside our tool

1. **Plan the stream** from the config: start time, number of batches, batch length, events per batch, partition layout, first checkpoint number.
2. **Generate clean events** with event times spread over each batch window and an ingest time a few seconds to minutes later. Related events (for example several events per shipment) reuse the same parent ids.
3. **Assign events to batches** by arrival (ingest) time. Each batch becomes one partition file and one checkpoint line.
4. **Apply batch-level defects.** These act on whole batches or windows: drop a batch, copy rows into a later batch, move event times back, multiply volume, shift a field's distribution, switch the schema from a given batch onward.
5. **Apply row-level defects** in the usual way: one defect per row, root cause only.
6. **Write** the partitioned files and `_checkpoints.jsonl`. Rows stay in arrival order.
7. **Validate** by re-reading the files and checkpoint log, and compare findings with the ledger in both directions.

## What is different from normal mode

- **Time is a first-class field.** Events have an event time (when it happened) and an ingest time (when it arrived). "Late" means ingest time is much later than event time.
- **Defects can target a batch or time window**, not only a row. The ledger needs a way to say "batch 5 missing" or "volume spike in batch 7", with a record count that may be zero.
- **Some checks compare groups.** Volume spike and distribution shift are only visible against the other batches. The sample uses simple thresholds:
  - volume: batch count greater than 3 times the median batch count
  - drift: batch mean greater than 2 times the median of batch means (at least 10 values)
  - timestamp gap: more than 30 minutes with no events, unless a missing checkpoint explains it
- **Two schema versions** exist (v1 and v2). The config says from which batch v2 applies, and records from then on must follow v2.
- **Duplicates are intentional copies** from earlier batches, so the original and the copy must both be recorded in the ledger.
- **A missing batch has no rows to flag.** The validator must find it from the checkpoint log, not from the data files.

## Config shape (from the sample)

```json
{
  "mode": "pipeline",
  "seed": 20261124,
  "profile": "anomaly_rich",
  "pipeline": {
    "stream": "shipment_events",
    "start": "2026-11-24T00:00:00Z",
    "batches": 12,
    "batch_minutes": 60,
    "events_per_batch": 40,
    "allowed_lateness_minutes": 60,
    "checkpoint_start": 101,
    "partitioning": "ingest_date=YYYY-MM-DD/hour=HH/part-00000.jsonl"
  },
  "defects": [
    {"defect_id": "MISSING_BATCH", "target": {"batch": 5}},
    {"defect_id": "VOLUME_SPIKE", "target": {"batch": 7}, "params": {"multiplier": 4}},
    {"defect_id": "SCHEMA_DRIFT", "target": {"from_batch": 10}},
    {"defect_id": "DUPLICATE_RECORD", "target": {"from_batches": [0,1,2], "to_batch": 4}, "count": 4}
  ]
}
```

We may design our own layout (FAQ Q8) if it carries the same information.

## Ideas for our design

- **Keep determinism.** All batch timing, duplicates and late events come from the seeded random generator, so the same seed gives the same hashes. Hash every partition file and the checkpoint log in the manifest.
- **One module for stream planning**, separate from the row generator, so API mode and normal mode reuse the generator unchanged.
- **Batch defects are injector plugins** with the same shape as row defects: `apply(batch plan)` and `check(written files)`.
- **Order of operations matters.** Apply batch-level defects (drop, duplicate, late) after clean rows exist, and avoid overlapping targets, as with BART's non-overlapping contexts.
- **Validator checks for this mode:** checkpoint continuity, per-batch record counts versus the checkpoint log, duplicate `event_id` across batches, late arrivals against `allowed_lateness_minutes`, volume and drift thresholds, timestamp gaps, schema version per record.
- **UI:** a timeline of batches with the planted problems marked, which doubles as the demo for requirement 13.

## Research support

None of the four papers (BART, GouDa, Schemathesis, DOMINO) cover time, batches or streams. The only general ideas that carry over are detectability and non-overlap from BART, and root-cause-only reporting. Pipeline mode is our own design, with P03 as the reference.

## Open questions

- How to represent a missing batch in the ledger (record count zero, plus the expected checkpoint id).
- Whether late events should live in the batch they arrive in, or also leave a trace in the batch they belong to.
- Whether to support a streaming-style output (one event per file or message) in addition to hourly partitions.

# Pipeline mode: what the defect engine needs from other modules

Checked against `main` at `1cc79c1` (branch `arpit/pipeline`). Re-check after every pull; move a row to "Available" when
main provides it and the engine uses it. Plan: [PIPELINE_PLAN.md](PIPELINE_PLAN.md).

## Available in main and used

| Need | Where | Used for |
|---|---|---|
| Timed clean events (batches, checkpoints, schema version) | `generate/stream.py`, `planner/stages.make_pipeline_plan` | every pipeline run |
| Extra clean events for a spike | `generate.extra_event` | `VOLUME_SPIKE` |
| Writing partitions, checkpoint log and ledger | `runner/modes.run_pipeline` | every pipeline run |
| Loading the drift schema named by `to_schema` | `runner/modes._drift_schema` | `SCHEMA_DRIFT` |
| Stream checks: checkpoint continuity, volume, distribution, timestamp gap, late arrival, duplicates, drift | `validate/pipeline.py` | proof that each defect is found |
| Outlier check function | `validate/checks.py` (dataset mode only, see N1) | not usable in pipeline mode yet |

## Not available: left to the owner

| # | Need | Owner | What happens today | Wanted | Affects |
|---|---|---|---|---|---|
| N1 | Pipeline validator runs the `outlier` anomaly check | validator (`validate/pipeline.py`) | `validate_pipeline` calls `validate_records` without `anomaly_checks`, so every `VALUE_OUTLIER` in a stream is "missed" and the pack FAILs | pass the config's outlier checks to `validate_records` | phase 23 |
| N2 | Batch sizes vary around `events_per_batch` | generator (`generate/stream.py`) | every batch has exactly 40 events; the sample has 36 to 46, so P03 gives 564 records against 565 | seeded variation per batch | realism only |
| N3 | The pack's saved config shows checks the engine adds | runner (`runner/modes.run_pipeline`) | `input/generation_config.json` is written before planning, and the validator reads the original config | write inputs and validate with `PipelineResult.config` | phase 23 |
| N4 | Default `anomaly_checks` for an uploaded pipeline schema | server (`api/app._skeleton`) | no checks, so a spike, gap or shift cannot be detected: FAIL | add volume, distribution and timestamp checks to the skeleton | phase 23 |
| N5 | A way to give a batch to a batch defect added in the UI | UI and `api/scenario.build_config` | a new rule gets only entity and field; the engine refuses it ("target.batch is missing") | a batch input per batch rule | UI runs |
| N6 | Shortfall reasons shown to the user | runner and server | `run_pipeline` (and `run_api`) drop `result.shortfalls`: a refused rule just has no ledger rows | write shortfalls into the manifest or report and show them | all refusals (phase 22) |

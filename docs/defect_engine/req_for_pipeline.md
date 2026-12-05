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

## Not available: left to the owner, to be added after the merge

| # | Need | Owner | What happens today | Wanted, and what to do in the engine afterwards |
|---|---|---|---|---|
| N1 | Pipeline validator runs the `outlier` anomaly check | validator (`validate/pipeline.py`) | every `VALUE_OUTLIER` in a stream is refused (it would be reported as missed) | pass the config's `anomaly_checks` to `validate_records`; then set `OUTLIERS_VALIDATED = True` in `defects/defects/batch/checks.py` |
| N2 | Batch sizes vary around `events_per_batch` | generator (`generate/stream.py`) | every batch has exactly 40 events; the sample has 36 to 46, so P03 gives 564 records against 565 | seeded variation per batch |
| N3 | The pack can carry checks the engine suggests | runner (`runner/modes.run_pipeline`) | the input config is written before planning; an anomaly without its check is refused | optional: add `PipelineResult.suggested_checks` to the config before writing inputs and validating |
| N4 | Default `anomaly_checks` for an uploaded pipeline schema | server (`api/app._skeleton`) | spikes, gaps and shifts on an uploaded schema are refused; the run passes without them | add volume, distribution (with a field) and timestamp checks to the skeleton |
| N5 | A batch input for a batch rule in the UI | UI and `api/scenario.build_config` | not blocking: the engine picks a free batch (phase 23) | optional: let the user choose the batch |
| N6 | Shortfall reasons shown to the user | runner and server | `run_pipeline` (and `run_api`) drop `result.shortfalls`: a refused rule just has no ledger rows | write shortfalls into the manifest or report and show them |
| N8 | Boundary values on nested fields | merge of `arpit/api` (its phase 18) | `location.lat` and the like are reported as a shortfall | nothing more after the merge; re-test with a nested boundary case |
| N7 | A sparse stream stays within its continuity check | generator or validator | with few events per batch (8 or fewer on P03) clean data pauses over 30 minutes and the pack FAILs; the engine only warns | spread events so pauses stay under the limit, or scale the limit with `events_per_batch` |

# Phase 22: pipeline clear refusals

Branch `arpit/pipeline`. Plan: [../PIPELINE_PLAN.md](../PIPELINE_PLAN.md).

## Built
- `defects/defects/batch/targets.py` (new): checks every rule against the stream before anything is applied. Refused with
  a reason: unknown defect id; keys and relationships; a missing or out-of-range batch (and batch lists with no real
  batch); the same spike, gap, shift or missing batch twice on one batch; a second schema drift; anything delivered
  into or measured on a missing batch; a gap on batch 0 or right after a missing batch; a shift on a field the drift
  has renamed; a shift on a field that does not exist.
- A re-delivery or late-event rule without `to_batch` gets a later free batch, after its source batches.
- `drift.py` skips missing batches and re-delivered copies; re-delivery takes sources only from before the drift.

## Fixed (found by running every pair of batch defects)
- Crashes: delivery into a missing batch, drift over a missing batch, unknown id, bad or missing batch.
- Unseen defects: re-delivery after a drift (the copy was converted and no longer matched), colliding batch defects.

## Tests
`code/test/defects/packs/test_pipeline_refusals.py`: every pair of the seven batch defects on one batch and on
neighbouring batches through runner and validator, each refusal reason, chosen batches.

## Not in this phase
Spikes, gaps and shifts still need `anomaly_checks` in the config, and outliers are not checked in pipeline mode
(phase 23; see N1, N3 and N4 in [../req_for_pipeline.md](../req_for_pipeline.md)).

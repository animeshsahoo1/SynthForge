# Phase 24: pipeline profile budget

Branch `arpit/pipeline`. Plan: [../PIPELINE_PLAN.md](../PIPELINE_PLAN.md).

## Built
- A profile's batch defects get their batches from the same chooser as rules without a batch, so a short stream takes
  what fits (before: nothing under 8 batches) and each refusal says why. 8 batches now also get the missing batch.
- The bad share that sizes re-deliveries and late events comes from the config (entity, then dataset), then the
  profile. A share the profile has and the config lowers to 0 switches those batch defects off.
- `MALFORMED_DATE` may sit on the stream's event time from a profile: an unreadable time cannot look late (as in P03).
- A warning when the clean stream already pauses longer than the continuity check allows (very few events per batch).

## Decisions
Row defects keep the existing quality-mix precedence. Re-deliveries and late events are counted on top of the row
share, as before.

## Tests
`code/test/defects/packs/test_pipeline_profiles.py`: seven profiles on 2, 3, 5 and 8 batches through runner and
validator. Defect engine tests: 1129 passed, 1 skipped.

## Limit
A very sparse stream still fails validation on its clean data (N7 in [../req_for_pipeline.md](../req_for_pipeline.md)).

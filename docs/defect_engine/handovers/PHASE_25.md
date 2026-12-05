# Phase 25: pipeline boundary cases

Branch `arpit/pipeline`. Plan: [../PIPELINE_PLAN.md](../PIPELINE_PLAN.md).

## Built
- `boundary_cases` in a pipeline config are planted (before: silently ignored) on delivered events that carry no other
  defect, optionally within `target.batches`; ledger class `boundary_valid`.
- The event stays where it was delivered. An edge of `ingest_time >= event_time` sets the arrival time to the event
  time. Values on the event time, checkpoint id or schema version are refused, as are other entities.

## Tests
`code/test/defects/packs/test_pipeline_boundary.py`.

## Limit on this branch
Boundary values on nested fields (such as `location.lat`) are built on `arpit/api` (phase 18) and arrive when that
branch is merged; here they are reported as a shortfall.

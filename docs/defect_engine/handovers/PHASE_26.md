# Phase 26: pipeline script, end-to-end tests, notes

Branch `arpit/pipeline`. Plan: [../PIPELINE_PLAN.md](../PIPELINE_PLAN.md).

## Built
- `scripts/run_pipeline_pack.py`: builds a pack with the real pipeline and prints each batch, what was planted, what
  was refused and which check to add.
- `code/test/defects/packs/test_pipeline_end_to_end.py`: a made-up bike share stream run through the runner and
  validator, and checked a second time from the written files by a checker that shares no code with either.
- Pipeline section in `docs/modules/defects.md`.

## Tests
Full suite on this branch: 2142 passed, 31 skipped, 1 failed (`test_committed_report_is_current`, already failing on
`main`).

## Waiting on others
[../req_for_pipeline.md](../req_for_pipeline.md), N1 to N8.

## Merge note
`arpit/api` also adds to `docs/modules/defects.md`; keep both sections.

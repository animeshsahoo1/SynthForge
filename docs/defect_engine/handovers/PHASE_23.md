# Phase 23: pipeline anomalies that can be found

Branch `arpit/pipeline`. Plan: [../PIPELINE_PLAN.md](../PIPELINE_PLAN.md).

## Built
- `defects/defects/batch/checks.py` (new): what each config check can find. A spike, gap or shift is planted only when
  its check is in `anomaly_checks`; otherwise it is refused with the exact check to add, also returned in
  `PipelineResult.suggested_checks`. Late events need `pipeline.allowed_lateness_minutes`.
- Sizes come from the check: spike multiplier above the volume factor, gap longer than the allowed minutes, shift well
  above (or, if the field cannot rise, below) the drift factor, verified on the drawn values. Rules whose own
  parameters are too small are refused. At most a minority of batches can carry a spike or shift.
- A batch rule that names no batch (as the UI creates them) gets a free one; a shift with no field takes the watched one.
- Stream outliers are refused until the pipeline validator runs outlier checks. The switch is
  `checks.OUTLIERS_VALIDATED`; placement already keeps outliers off shifted batches.

## Fixed
Config without `anomaly_checks`, and the `anomaly_rich` profile (85 outliers that also hid the shift): FAIL before,
PASS now.

## Tests
`code/test/defects/packs/test_pipeline_anomalies.py`.

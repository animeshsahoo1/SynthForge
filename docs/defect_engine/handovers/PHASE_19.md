# Phase 19: API clear refusals

Branch `arpit/api`. Plan: [../API_PLAN.md](../API_PLAN.md).

## Built
- `defects/providers/api.py` `refused()`: before planning, rules API mode cannot apply become shortfalls with a reason:
  unknown defect id; pipeline-only defects (missing batch, spike, gap, shift, drift, late event); defects that add or
  remove records (duplicate record, duplicate key, orphan). A rule id in `invalid_items_from` or `invalid_from` that is
  not a defect rule is reported. Refused rules get no bodies (`layout()` uses the same filter).
- A config that named rules, even if all were refused, does not fall back to the profile.
- `planner/eligibility.py`: duplicates and orphans are never eligible in API mode, so a profile does not pick them.
- Outliers on requests (`VALUE_OUTLIER`) are anomalies: valid request, `201`, flagged in the ledger.
- Tests: `code/test/defects/packs/test_api_refusals.py`, including every organiser profile on its own in API mode.

## Checked
No API config in the probes crashes; each refused rule has a reason. Through the runner and validator: PASS.

## Limits
The sample API schemas have no number field with room above the outlier fence (`model_year` 1990-2027; hotel `adults`,
`children`), so an outlier there is a shortfall ("not enough eligible free rows"), which is correct.

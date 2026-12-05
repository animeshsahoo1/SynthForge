# Phase 18: API boundary cases

Branch `arpit/api`. Plan: [../API_PLAN.md](../API_PLAN.md).

## Built
- `defects/providers/api.py`: `boundary_cases` on the request entity go on single requests. Each one adds one request
  (listed like a counted defect), which stays valid: expected `201`, ledger class `boundary_valid`, check `none`.
  A boundary case on another entity is reported as a shortfall. A `boundary` profile with no rules works too.
- `defects/defects/value/valid.py`: boundary values and outliers work on nested fields (`vehicle.model_year`).
- `defects/adapters/rules.py` `edge`: strict comparisons (`<`, `>`) put the value one step past the other field
  (R01: end one second after start); new edge for `max_duration_minutes` (R02: exactly 240 minutes).
- Tests: `code/test/defects/packs/test_api_boundary.py` (bodies from the generator, as the runner makes them).

## Checked
Through the real runner and validator, PASS with 0 missed and 0 unexplained: P04 plus 9 boundary cases, and the boundary
profile alone. P04 as written is unchanged.

## Limits
- `start_time` min (2026-01-01) cannot be placed: no request can take it without breaking R02. Reported as a shortfall.
- `contact_email` at max length breaks the email shape on main; `fit()` from `arpit/webform` (phase 13) fixes it.

# Phase 21: API run script, tests, docs

Branch `arpit/api`. Plan: [../API_PLAN.md](../API_PLAN.md).

## Built
- `scripts/run_api_pack.py`: builds an API pack with the real pipeline and prints every case (class, expected status,
  errors, rules, "on a limit" or "flagged") and the shortfalls. Options `--profile`, `--valid`, `--bad-pct`, `--seed`.
- `code/test/defects/test_api_mode.py`: five settings (P04 as written, negative profile, boundary profile, weighted rules,
  boundary cases) through generator, engine, runner and validator; P04 through the runner matches the sample's ledger and
  outcome sheet; identical ZIP bytes on rerun.
- Module note `docs/modules/defects.md`, section "API mode: how cases are counted".

## Test result
Whole `code/test`: 1481 passed, 33 skipped (Python 3.15, PostgreSQL not installed). Main before phases 17 to 21: 1365 passed, 33 skipped.

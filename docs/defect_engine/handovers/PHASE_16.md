# Phase 16: web form runs, tests, docs

**Done on** branch `arpit/webform`.

- `scripts/run_web_form.py`: pack through the real pipeline plus `<config id>.web_form.json` (pairs, inputs, shortfalls).
- `code/test/defects/fixtures/forms/`: a second, fictional form (library card application).
- `code/test/defects/test_web_form.py`: both forms end to end through the team validator, identical reruns, and the
  sample config's ledger matching sample pack P05 in classes, defects, fields and checks.
- Module note `docs/modules/defects.md`, section "Web form mode".

## Decisions and deviations
The planned `providers/form.py` was dropped: on main the runner's stages already run a dataset config, so a separate
provider would only duplicate them.

## Test result
1412 passed, 19 skipped (whole `code/test`, Python 3.15, PostgreSQL not installed). Main before these phases: 1240 passed, 19 skipped.

# Phase 17: API case budget

Branch `arpit/api`. Plan: [../API_PLAN.md](../API_PLAN.md).

## Built
- `defects/providers/api.py`: single requests are planned with the config's quality mix and the profile, as dataset rows
  are. A counted rule (`count`, `record_positions`) adds invalid requests to `valid_cases`; a weighted or percentage rule
  turns valid requests invalid within `bad_pct`; a config with no `defects` and no `boundary_cases` gets the profile's
  suggested defects. In the batch and the response cases a rule without a count stands for one row (as the UI assumes).
- `ApiResult.applied_rules`: every rule planned, profile ones (`AUTO...`) included, with requested and actual rows.
- Tests: `code/test/defects/packs/test_api_budget.py`.

## Checked
P04 unchanged (same ledger and outcome sheet as the sample). Through the real runner and validator, PASS with 0 missed and
0 unexplained: P04 and the team's hotel sample, profile only (60 % and 25 %), every rule weighted, percentage plus weight.

## Decisions and deviations
- The profile is used only when the config names no defects at all (same as dataset mode). A config naming only a replay
  or a response rule leaves the single requests clean.
- Batch and response cases stay out of the profile: they are listed one by one in `invalid_items_from` / `invalid_from`.

## For others (also in API_PLAN.md)
- Runner (`runner/modes.py`): the manifest's `applied_rules` is built from the config's rules, so profile rules are missing;
  `ApiResult.applied_rules` has them.
- UI (`api/scenario.py` `api_counts`): counts a rule with no count as one extra request; now only counted rules add requests.

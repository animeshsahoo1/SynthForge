# Web form: what still depends on others

| # | Item | Who | Detail |
|---|---|---|---|
| W-1 | Bring branch `arpit/webform` into main | done | Merged; full suite passes |
| W-2 | Pairs and inputs on screen | UI, runner | `plan.report["pairs"]` and `["bad_inputs"]`; the runner does not write them into the pack |
| W-3 | Choosing `boundary_pairs` and `bad_inputs` in the UI | done | Scenario step, "Web form tests" card (form mode); `api/scenario.py` maps `boundaryPairs`/`badInputs` to the config keys |
| W-4 | Backend for the UI | done | `synthforge/api` exists |
| W-5 | Blanking a primary key fails reconciliation | defects, validator | Seen on untouched main: `BLANK_VALUE` on `registration_id`. The ledger names the record by its old key, the validator by the blank one. Automatic runs never target keys |

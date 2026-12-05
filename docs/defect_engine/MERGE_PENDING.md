# Web form: what still depends on others

| # | Item | Who | Detail |
|---|---|---|---|
| W-1 | Bring branch `arpit/webform` into main | whoever merges | Phases 13 to 16, one commit each |
| W-2 | Pairs and inputs on screen | UI, runner | `plan.report["pairs"]` and `["bad_inputs"]`; the runner does not write them into the pack |
| W-3 | Choosing `boundary_pairs` and `bad_inputs` in the UI | UI | Config keys; see `docs/modules/defects.md` |
| W-4 | Backend for the UI | team | `synthforge/api` is empty on main `6e7e894` |
| W-5 | Blanking a primary key fails reconciliation | defects, validator | Seen on untouched main: `BLANK_VALUE` on `registration_id`. The ledger names the record by its old key, the validator by the blank one. Automatic runs never target keys |

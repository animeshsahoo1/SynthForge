# Phase 15: form-style bad inputs

**Done on** branch `arpit/webform`.

- `planner/inputs.py`: the styles, and the setting `bad_inputs` (`off` by default, `within_budget`, `all`).
- `defects/value/simple.py`: `INVALID_ENUM` near misses (`style`: `wrong_case`, `padded`).
- `defects/value/parse.py`: variants may use `<domain>` without `<local>`.
- `defects/value/valid.py`: multi-byte text at `max_length` (valid).
- `engine.py`, `planner/select.py`: plan and report them. Test checker's email pattern now matches the validator's.
- Tests: `unit/test_bad_inputs.py`.

## Decisions and deviations
- Opt-in, so runs the team already has are unchanged.
- No new catalog defects: every style is a variation of an organisers' defect, so ledger columns and checks are the same.
- `within_budget` uses what is left after named defects and pairs. Under the boundary profile nothing is usually left,
  and the shortfall says so; use `all` there.

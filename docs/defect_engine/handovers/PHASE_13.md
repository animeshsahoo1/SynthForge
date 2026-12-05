# Phase 13: more boundary limits

**Done on** branch `arpit/webform` (from main `6e7e894`).

- `planner/coverage.py`: lists every limit a schema declares and one boundary case per reachable limit, with reasons for the rest.
- `defects/value/valid.py`: edges of conditional rules (present where required, empty where not), email and URL lengths keep their shape.
- `defects/value/limits.py` (`fit`), `adapters/rules.py` (`applies`), `planner/autotarget.py` uses `coverage`.
- Tests: `unit/test_form_boundaries.py`.

## Decisions and deviations
Phase 12 (dates, unique fields) was not carried over: main already handles both its own way. Repeated blank or invalid
values on a unique field pass the team validator, which does not report a repeat on a field that already fails.

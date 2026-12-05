# API contract mode: completing the defect engine side (phases 17 to 21)

Branch `arpit/api`, from main `cfd6240`. Baseline: 1365 passed, 33 skipped (whole `code/test`).

## Where it stands
API mode works when every defect has a fixed `count` (sample P04, the team's hotel sample, 8 API extras). The provider
(`defects/providers/api.py`) empties the quality mix and the profile and plans only counted rules, so anything else the
UI or a profile asks for is lost without a message:

| Config | Now |
|---|---|
| Profile only, no `defects` | no bad cases |
| Rule with `weight` or `percentage` | at most one row, or none; a body is still set aside for it |
| `boundary_cases` | ignored |
| Duplicate record or key | run crashes |
| Envelope defects on batch items | not supported |

## Rule for every phase
Edit only module 2 files (`defects/`, `planner/stages.py` where needed, `code/test/defects/`, `docs/`). Anything in the
runner, validator or UI is written down in `MERGE_PENDING.md`, not changed. A phase is done when its tests pass, P04 still
matches the sample, the team's API sample still passes the validator, and its handover is written.

## Phases

| Phase | Work | Done when |
|---|---|---|
| 17 Case budget | Single requests follow the quality mix and profile like dataset rows: counted rules add invalid requests (as now); weighted and percentage rules and a profile with no `defects` turn some of the `valid_cases` invalid, within `bad_pct`. Only counted rules reserve extra bodies. Shortfalls for what does not fit | Profile-only `negative` run gives about `bad_pct` invalid requests; weighted rules share the budget; every change is in the ledger and the outcome sheet |
| 18 Boundary cases | `boundary_cases` (and boundary suggestions of a profile) on single requests: value exactly on a limit, expected `201`, ledger class `boundary_valid` | Each boundary request is valid for the validator and listed with check `none` |
| 19 Clear refusals | Defects that add or remove bodies (duplicates, orphans, broken keys, batch defects) give a shortfall "not available in API mode" instead of a crash; anomalies (outliers) are valid requests (`201`), flagged; a rule id named in `invalid_from` that does not exist is reported | No API config crashes the engine; every rule that was not applied has a reason |
| 20 Batch items | `UNKNOWN_FIELD` on batch items (per-item `422`); header, content-type and malformed-body defects on a batch go to a separate whole-batch call | Engine side done and tested; runner and validator side listed for their owners |
| 21 Run script, tests, docs | `scripts/run_api_pack.py` (pack plus a case table), end-to-end tests on P04 and the team sample with each new setting, reruns identical, module note, handovers | Whole suite passes; P04 unchanged |

## Decision taken in phase 17 (change it here if you disagree)
A percentage is of the single requests, as in dataset mode: weighted and percentage rules make valid requests invalid
rather than adding new ones, so `valid_cases` plus the counted defects is still the total the UI shows.

## Progress

| Phase | Status | Handover |
|---|---|---|
| 17 Case budget | done | handovers/PHASE_17.md |
| 18 Boundary cases | done | handovers/PHASE_18.md |
| 19 Clear refusals | done | handovers/PHASE_19.md |
| 20 Batch items | done (engine side) | handovers/PHASE_20.md |
| 21 Run script, tests, docs | done | handovers/PHASE_21.md |

## Depends on others
- UI (`api/scenario.py` `api_counts`): done. Only counted rules add requests; batch and response rules without a count stand for one.
- Runner (`runner/modes.py`): build the manifest's `applied_rules` from `ApiResult.applied_rules` (phase 17), so profile rules appear.
- Runner and validator: a config without a batch or response-contract section fails validation (files missing).
- Runner and validator: a whole-batch call with a request-level fault (malformed JSON, content type, missing header), written like `batch_request_oversize.json`. Until then the engine refuses these on batch items (phase 20).
- Module 4: `RESPONSE_CONTRACT_BREAK` variant `derived_mismatch` waits for the derived rule types.
- Boundary pairs for API requests, and email or URL values at max length, come with `arpit/webform` (phases 13 and 14) once it is in main.
- UI (`api/scenario.py` `api_counts`): done. Each request boundary case adds one valid request (phase 18).

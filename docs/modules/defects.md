# Module 2 · Planner, defects and anomaly ledger

**Owner:** person 2 · **Code:** `defects/` (engine), `planner/` (runner stages) · **Tests:** `code/test/defects/`, `code/test/contracts/`

## What it does
Takes clean records, the canonical schema, a generation config and the defect catalog. Decides how many records
get which defect, changes them, and writes the anomaly ledger: what was changed, where, and which check should catch it.

## How
1. **Plan.** Quality mix (rule over field over entity over dataset over profile) gives a row budget per entity.
   Explicit rules (count, percentage, record positions) come first; weighted rules share the rest. A config with
   only a profile gets targets from the profile's suggested defects.
2. **Select.** Eligibility depends on schema features, never on the mode name. Locks keep one defect per row.
3. **Apply.** Boundary and anomaly changes, then derived fields are recalculated, then bad defects.
4. **Record.** Every change is a ledger row. Anything not delivered is a shortfall with a reason.

## Record classes
good, bad, anomaly (valid but flagged), boundary_valid (at a limit, valid, not flagged).

## Modes
One set of defects. `providers/api.py` lays them over requests, batch items and response cases;
`providers/pipeline.py` over timed batches and adds batch defects (spike, gap, shift, re-delivery, late event,
schema drift, missing batch). Web forms use dataset mode.

## Web form mode
A web form is `mode: dataset` with one table, so it uses the same engine. Two settings in the generation config:

| Key | Values | Default |
|---|---|---|
| `boundary_pairs` | `within_budget`, `all`, `off` | `within_budget` for a profile with just-outside testing, else `off` |
| `bad_inputs` | `off`, `within_budget`, `all` | `off` |

- **Limits:** every field bound, length, item count and rule edge gets a boundary value that passes, or a stated reason
  why no row can take it.
- **Pairs:** each limit also gets a value just outside it that fails, where the catalog has a way to build one. Pairs are
  planned when the config names no `defects` or `boundary_cases`.
- **Form-style bad inputs:** wrong-case and padded choices, spaces or a tab only, malformed email and URL, disallowed
  characters, each failing one check; plus text of exactly `max_length` multi-byte characters, which must pass.
- **Where to see them:** `report["pairs"]` and `report["bad_inputs"]` on the plan; ledger notes name the limit or style.
- **Run:** `python scripts/run_web_form.py` (the sample registration form, all pairs and styles, about 160 rows);
  `--keep --pairs off --inputs off` runs the sample config as written.

## Pipeline mode
- **Batch anomalies need their check.** A volume spike, timestamp gap or distribution shift is planted only when the
  matching entry is in `anomaly_checks`, sized so that the check finds it; late events need
  `pipeline.allowed_lateness_minutes`. A refusal names the check to add. Stream outliers are refused until the pipeline
  validator runs outlier checks.
- **Batches:** a rule may name its batch or leave the engine to pick a free one. Colliding or impossible rules are
  reported as shortfalls, never crashes. Spikes and shifts stay a minority, because they are judged against the median.
- **Profiles** place what fits the stream; the config's quality mix sizes re-deliveries and late events.
- **Boundary cases** sit on delivered, untouched events and never move them to another batch.
- **Run:** `python scripts/run_pipeline_pack.py` (sample P03), or give a config; `--profile`, `--batches`, `--events`,
  `--bad-pct`, `--seed`. It prints each batch, what was planted and what was refused.
- **Waiting on other modules:** [../defect_engine/req_for_pipeline.md](../defect_engine/req_for_pipeline.md).

## Determinism
All randomness comes from named streams derived from the seed. Reruns of the five sample configs are byte-identical.

## Adding a defect
Subclass `Defect` (or `ValueDefect`) and register it. Batch defects are functions listed in `defects/batch/stream.py`.

## How it is wired into the project

- **Code:** the engine is `synthforge.defects` (his package, moved as it was). `synthforge.planner` gives the runner its two
  stages: `make_plan(schema, config)` generates every table with module 1, applies the defects and keeps the result;
  `inject(schema, config, plan, entity, rows)` returns one entity's rows and its ledger rows, in the organisers' ledger columns.
  Both take plain dicts or typed models. Dataset (ETL) mode. `make_api_plan` and `make_pipeline_plan` do the same for API
  and pipeline configs: module 1 generates the clean bodies or the clean timed events, the engine's providers add the defects.
- **Data it needs:** the organisers' defect catalog and the nine profiles are bundled in `defects/data/`.
- **See it:** `cd code && python -m synthforge.planner ../samples/etl/config_defects.json` prints requested against generated,
  anything not delivered, and every ledger row (what changed, where, which check should catch it).
- **Evidence:** 189 engine tests; contract tests (`code/test/contracts/`) run the demo and the organisers' P02 answer key through
  the generator and the engine: every requested defect applied, untouched rows equal the generator's rows (apart from
  recalculated totals), no defect on a row the ledger does not name, same seed same bytes.

## Fixed while merging

- **Date shape.** The engine read dates and timestamps only as ISO text; the generator's rows carry real `date` and `datetime`
  objects, so every date looked invalid, the date rules (R03, R04) could not be broken (orders: 8 bad rows instead of 10) and the
  stream code crashed when sorting arrivals. It reads both, writes a time in the cell's own type, and the ledger prints a real
  timestamp as `2026-07-18T10:00:00Z`. Every engine test now runs twice, on text rows and on generator-shaped rows.
- **Unique fields** no longer get the same bad value in two rows (`OUT_OF_RANGE` just_outside gave max + 1 to all; `INVALID_TYPE`
  gave `'twelve'` to several): such rows are spread apart by row index.
- **Event time** is part of the delivery: a boundary or value defect on it made events look late with nothing in the ledger.
- **Custom profile:** the template's `<placeholders>` are ignored (`planner/profile.py`), so a profile that still holds `<0-100>`
  no longer crashes a pipeline run.
- **Row tags** after injection: `_position` is the row's real place, no two rows share a `_row_id`; API bodies drop the generator's
  tags and carry `_case_id`; pipeline events carry `_batch`, `_position` and a unique `_row_id` (the ledger's `file:line`).
- **Pipeline and API data from module 1:** `generate/stream.py` places events on the pipeline timeline (batch windows, arrival
  delay, checkpoint, schema version), and the API layout's body counts are generated. Both reconcile with the engine's checkers
  on five seeds; P03 gives the organisers' 105 ledger rows and P04 their 17.

## Open items

- **Random stream:** done. `adapters/rng.py` now re-exports `synthforge.rng.stream`, so the whole project has one random source. The swap
  exposed one placement case in the profile-only batch picker (a timestamp gap beside a missing batch), fixed and tested.
- **Ledger ids** (L0001...) come from the engine's order; the runner writes entity by entity, so ids in the file are not in order
  (still unique).
- **Memory:** whole tables are held in memory (fine to a few hundred thousand rows).
- **Validator contract test** waits for module 4's validator (see section 14 of `MODULE1_PLAN.md` for the counting convention).
- Stand-in readers (`adapters/rows.py`, `api_rows.py`, `events.py`) are now only for tests: `adapters/native.py` switches them to the
  generator's row shape.

## API-mode bonus defects (FAQ Q24)

Eight defects beyond the organisers' 22, for API mode only (a dataset config that names one gets a shortfall "needs API mode"):

| Defect | What the request or response looks like | Check | Status |
|---|---|---|---|
| `ARRAY_DUPLICATE_ITEMS` | a value repeated in an array with `unique_items` | `array_unique` | 422 |
| `UNKNOWN_FIELD` | a key the contract does not have (`params.name`) | `unknown_field` | 422 |
| `MALFORMED_JSON` | body is text that is not JSON (`params.variant`: `trailing_comma`, `truncated`, `single_quotes`, `unquoted_key`) | `malformed_json` | 400 |
| `WRONG_CONTENT_TYPE` | `Content-Type` is not `application/json` (`params.value`) | `content_type` | 415 |
| `MISSING_REQUIRED_HEADER` | a required header is left out (`params.header`, default `Idempotency-Key`) | `missing_header` | 400 |
| `IDEMPOTENCY_REPLAY` | an earlier valid request is sent again with the same `Idempotency-Key` (a new case at the end of the single requests) | `idempotency_replay` | 409 |
| `BATCH_SIZE_VIOLATION` | an extra batch (`BATCH-02`, `batch_request_oversize.json`) with `api.batch.max_items` + 1 items (default 20) | `batch_size` | 413 |
| `RESPONSE_CONTRACT_BREAK` | a response-contract case with a required field missing or a wrong type (`params.variant`: `missing_required`, `wrong_type`) | `required` / `type` | violates |

Limits: the header, malformed-body and unknown-field defects apply to single requests, not batch items. Every request carries the headers in `api.required_headers` (or `Idempotency-Key` when a replay or missing-header rule is used). Code: `defects/defects/api/` (engine), `providers/api.py` (replays and oversize batches), `runner/modes.py` (headers, raw bodies, statuses), `validate/api.py` (the checks).
## Extras: our own defect types, counts with their maths, pre-flight, clean twin

- **Extra defect types (FAQ Q24)** are in `defects/data/extra_defect_catalog.json` (the organisers' catalog stays untouched; `planner.stages._catalog()` loads both, 27 types in all). Each one fails exactly its expected check, never touches a primary key, and gives a shortfall where it cannot apply:

  | defect_id | Targets | Check |
  |---|---|---|
  | `ENUM_CASE_MISMATCH` | category (`SHIPPED` -> `shipped`) | enum |
  | `WHITESPACE_PADDING` | string with a pattern (`' C-0012 '`) | pattern |
  | `TOO_SHORT` | string with min_length | length |
  | `ARRAY_SIZE_VIOLATION` | array with max_items/min_items | array_size |
  | `MALFORMED_FORMAT` | email without `@`, UUID short a character, URL without scheme | type |

- **Counts that show the maths:** `defects.explain.explain(...)` gives one sentence per defect rule, for example "orders bad budget: 12% (entity level) of 80 rows = 9.6 -> 10 (round half up); minus 4 row(s) already taken by count/percentage rules = 6; split by weight 1:1:1:1:1 over D11, D12, D13, D14, D15 (largest remainder, ties to the earlier rule) -> 2". It re-derives the planner's numbers and never changes them; on P02 it gives the organisers' `defect_allocation`.
- **Pre-flight:** `python -m synthforge.planner.preflight config.json` (or `planner.preflight.preflight(schema, config)`) checks before generating and writes nothing. *Problems* stop the run (privacy gate, schema/config errors, rule definitions, a defect naming a missing entity/field/rule/relationship or an unknown id, quality-mix shares over 100%, volume errors). *Warnings* let it run: shortfalls with the engine's own reason (from a dry run on the real clean rows), pipeline defects outside pipeline mode, a target type the defect is not meant for, formats that will be skipped. *Counts* are the planned rows with their maths. Exit code 0 when ok, 1 otherwise.
- **Clean twin:** `"outputs": {"clean_twin": true}` also writes the rows before any defect to `output/clean/data/<format>/<entity>.<ext>` (per-entity formats), listed in the manifest with `"role": "clean_twin"`. The validator still reads only `output/data/`.


## API mode: how cases are counted (phases 17 to 21)

| Config asks for | What the requests get |
|---|---|
| A rule with `count` (or `record_positions`) | that many invalid requests, added to `api.valid_cases` (as in sample P04) |
| A rule with `weight` or `percentage` | valid requests turned invalid, within `bad_pct` (rule > field > entity > dataset > profile) |
| No `defects` and no `boundary_cases` | the profile's suggested defects, within its percentages |
| `boundary_cases` on the request entity | one extra request each, with a value exactly on a limit: expected `201`, ledger class `boundary_valid` |
| `VALUE_OUTLIER` | a valid request (`201`) flagged in the ledger as an anomaly |

- **Batch items and response cases** are listed by rule id (`invalid_items_from`, `invalid_from`); a rule there with no
  count stands for one row. `RESPONSE_CONTRACT_BREAK` is always a response case.
- **Refused with a reason** (a shortfall, never a crash): unknown defect ids, pipeline-only defects, defects that add or
  remove records (duplicates, orphans), request-level faults (malformed JSON, content type, missing header) on a batch
  item or response case, and rule ids in `invalid_from` that do not exist.
- **Rule edges:** strict comparisons put the value one step past the other field; `max_duration_minutes` gets exactly
  the longest duration allowed. Boundary values work on nested fields (`vehicle.model_year`).
- **See it:** `python scripts/run_api_pack.py` (P04), `--profile negative`, `--profile boundary --valid 20`, or a config
  path such as `samples/api/config.json`. Prints every case with its expected status and errors, and what was not done.

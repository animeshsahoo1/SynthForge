# Changes on branch `neha/gaps`

`neha/gaps` is a copy of `main` at 6e7e894. On top of it, it adds what the use case, the README template and
BUILD_PLAN sections 5 (Stage 2) and 6 (Stage 3) asked for and `main` did not have yet.

**Left out on purpose:**
- the web UI, the FastAPI web server and the Dockerfile;
- anything that uses Ollama.

**Test results:**
- Full suite: **1418 passed, 8 skipped**:
  `PYTHONPATH=code/src python -m pytest -q code/test`
- The suite also passes with `SYNTHFORGE_SAMPLES` pointing at the organisers' sample data, and at the team schemas.
- Every feature has its own tests in `code/test/gaps/`.
- For every feature, the code was also broken on purpose ("mutation checks") to confirm a test fails each time.

---

## Summary

| Gap | Commit(s) | What was added |
|---|---|---|
| — | fae2575 | PostgreSQL schema tests use the real generator |
| A | 42aa80b | All 249 ISO country codes and names; period seeding (rows spread over days); a clear error for `derived_sum` with a flat child volume |
| B | 7adbf43, f2d5bde | New rule type `status_dependent` |
| C | d8d45a9 | 5 new defect types, maths for each defect count, pre-flight check, clean twin; SQL INSERT reader rebuilds arrays and nested objects |
| D | b4e9851, 61ccf2d, 7928cf5 | Constraint coverage, check scorer, manifest `expected_quality`, evaluation report |
| E | 27ba598 | Config store: save, versions, clone, diff, export/import, rerun |
| F | 32461ff, 72a6d1a | Rule-based schema assistant |
| H | 10d9eea | Four sample configs (ETL, pipeline, API, web form), all passing the validator |
| I | 117d119 | README and architecture diagram |

---

## Gap A: countries, period seeding (42aa80b)

- **New `generate/countries.py`:** all 249 ISO 3166-1 alpha-2 codes with names.
  - New semantic types: `country.code`, `country.alpha2`, `country.name`.
  - String fields named `country_code`, `country_iso`, `iso_country` and similar get real codes automatically.
- **`period_seeding` in the config:** spreads an entity's rows over a date range.
  - Takes a fixed `per_day` count or a `{min, max}` range per day.
  - Each day's rows have their own seed, so adding a day does not change the other days.
- **`derived_sum` with a flat child volume:** used to crash with a `KeyError`. It now raises a clear `ConfigError`.
- Changed files:
  - `generate/countries.py` (new), `values.py`, `rows.py`, `relations.py`, `check.py`
  - test `code/test/gaps/test_countries_period.py`
  - doc `docs/modules/schema_data.md`

## Gap B: `status_dependent` rule (7adbf43, f2d5bde)

- **Full form:** `{"field": "status", "cases": [{"in": [...], "required": [...], "empty": [...], "allowed": {...}}]}`.
- **Short form:** `{"field": X, "when": {"field": S, "in": [...]}, "value": V}`.
- **Where it is supported:**
  - the rules module, which the validator uses;
  - the generator, which keeps the rule on clean rows;
  - the independent conformance check;
  - the defect engine, which breaks the rule on purpose.
- **Hotel demo:** rule R04 rewritten in the new form.
- Test: `test_status_dependent.py` (29 tests, including a full pack that passes). Doc: `docs/modules/rules.md`.

## Gap C: defect extras, pre-flight, clean twin (d8d45a9)

- **5 new defect types** (`defects/defects/value/extra.py` plus `data/extra_defect_catalog.json`):

  | Defect type | What it does |
  |---|---|
  | `ENUM_CASE_MISMATCH` | enum value in the wrong letter case |
  | `WHITESPACE_PADDING` | spaces added around a value |
  | `TOO_SHORT` | value below its minimum length |
  | `ARRAY_SIZE_VIOLATION` | too many or too few array items |
  | `MALFORMED_FORMAT` | email without `@`, UUID one character short, URL without a scheme |

  - Primary key fields are never targeted.
  - The organisers' catalog file is unchanged; ours is merged in at run time.
- **`defects/explain.py`:** shows the maths behind each defect count.
- **`planner/preflight.py`:** checks a config before anything is written, with a dry run that reports shortfalls.
  - It checks: privacy gate, models, rule definitions, defect targets, quality mix and formats.
  - Command line: `python -m synthforge.planner.preflight <config>`
- **Clean twin:** `outputs.clean_twin: true` also writes the data without defects to `output/clean/data/<format>/`.
- **Validator fix:** the SQL INSERT reader now rebuilds arrays and nested objects.
- Test: `test_defect_extras.py`. Docs: `docs/modules/defects.md` and `output_runner.md` (appended).

## Gap D: coverage, scorer, expected quality, evaluation (b4e9851, 61ccf2d, 7928cf5)

- **`report/coverage.py`:** which schema constraints at least one planted defect tests.
  - Command line: `python -m synthforge.report.coverage <pack>`
- **`report/scorer.py`:** scores *your own* validation findings against a pack's ledger.
  - It reports recall, precision, false alarms (on clean rows and on valid boundary rows), wrong check names and
    results per defect type.
  - It matches API case ids, pipeline `file:line` positions and rule findings.
  - Command line: `python -m synthforge.report.scorer <pack> <findings>`
- **Manifest `expected_quality`:** the validity rate per entity and the number of deliberate findings, in every mode.
  Computed from the organisers' ledgers, it matches their P01–P05 manifests exactly.
- **API and pipeline manifests:** `applied_rules` now records `requested_rows` and `actual_rows`.
- **`report/evaluate.py` and `scripts/evaluate.py`:** run each config twice and measure:
  - schema conformance;
  - requested vs actual quality mix;
  - recall and precision;
  - referential integrity;
  - formats;
  - reproducibility;
  - coverage.

  The results are written to `docs/EVALUATION.md` and `docs/evaluation.json`. All 4 sample configs pass every
  measure.
- Tests: `test_coverage_scorer.py`, `test_expected_quality.py`, `test_evaluate.py`.

## Gap E: config store (27ba598)

- Code: `store/__init__.py` and `store/__main__.py`.
- **Saving:**
  - checks the config model and the privacy gate first;
  - keeps a copy of the schema;
  - skips a save whose content is identical to an existing version.
- **Commands:** `list`, `versions`, `show`, `save`, `clone` (with dotted-path changes), `diff`, `export`, `import`,
  `rerun`. Example: `python -m synthforge.store save <config>`
- Test: `test_store.py`. Doc: `docs/modules/config_store.md`.

## Gap F: schema assistant (32461ff, 72a6d1a)

- Code: `assistant/`. It suggests fixes for missing keys, types, constraints, relationships, rules and privacy issues.
- Each suggestion comes with a patch, applied with `--apply S01,S02 --out fixed.json`.
- Rule-based: no LLM is involved.
- Test: `test_assistant.py`. Doc: `docs/modules/assistant.md`.

## Gap H: four sample configs (10d9eea)

All four are in `samples/configs/`, on Team T38's own fictional schemas:

| Config | Mode | Schema | Ledger rows |
|---|---|---|---:|
| `etl_library_loans.json` | dataset | `samples/etl/library_loans` (6 tables) | 59 |
| `pipeline_greenhouse_readings.json` | pipeline | `samples/pipeline/greenhouse_readings.v1` → `v2` | 108 |
| `api_hotel_bookings.json` | api | `samples/api/hotel_bookings` | 18 |
| `form_workshop_signup.json` | dataset | `samples/form/workshop_signup` | 21 |

All four pass the validator with 0 missed and 0 unexplained findings, and rerun to the same fingerprint.

**Fixes the demos needed:**

- **ETL demo** (`samples/etl/config_defects.json`): failed with 14 unexplained outliers. Fixed by switching to a
  normal distribution and setting outlier k to 3.
- **API demo:**
  - the config referenced a removed rule and defect ids that were not in the catalog. It was rewritten in the shape
    of the organisers' P04 sample;
  - the hotel schema was trimmed to rules R01, R04 and R06;
  - the OpenAPI `x-rules` were updated to match.
- **Generator rule order** (`generate/_derive.py`): presence rules run first, then compare rules in dependency order,
  then the other rules. Before this, the form demo produced 36 clean rows that broke a rule.
- **Schema drift** (`defects/defects/batch/drift.py`): adds a percent → ratio unit conversion.
- Test: `test_demos.py`.

## Gap I: README and architecture (117d119)

- **`README.md`:** the template replaced with every section. It covers:
  - problem and solution;
  - how to run;
  - schema inputs and config keys;
  - output formats and the pack layout;
  - field types, rules, defects and anomalies;
  - evaluation;
  - assumptions and limitations;
  - tech stack, security and team.
- **`artifacts/arch/architecture.svg`** plus **`artifacts/arch/README.md`:** the diagram, a Mermaid version, a
  components table and the design choices.

---

## Before merging the new `main` (cfd6240)

A test merge in a scratch copy showed:

- **Text conflicts:** only one file, `docs/modules/defects.md`. Keep both sections.
- **Two tests to update.** Neither is a bug:
  - `test_extra_catalog_is_well_formed...`: the catalog now holds 30 + 5 = 35 types, not 27.
  - `test_derived_sum_with_flat_child_volume_gives_clear_error`: main now supports this case. Drop the test and our
    `_check_derived_sums`.
- **Everything else** passes (1496 tests). The server test needs `fastapi` installed.
- **Duplicate demo configs:** main's interim configs (`samples/{api,form,pipeline}/config.json`) sit beside ours.
  The team should pick one set for the demo.
- **README:** after the merge, update the line "Not in this branch: web UI, HTTP API, Dockerfile".

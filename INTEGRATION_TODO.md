# Integration to-do: frontend and API

Written 6 Dec after merging the UI (`code/frontend/`, branch `mrudani/dev`) into `main` and reviewing it against the plan and the 17 requirements.
Tick items off as they are done. Owner: **5** = UI/API/Docker, **1** = schema and data (importers, generator), others by module.

## A. API (`code/src/synthforge/api/`, FastAPI on port 8080)

Contract the UI expects: `code/frontend/API_INTEGRATION.md` and `src/lib/api/contract.ts`. Errors are `{"error": {"code", "message", "details"}}`.

- [x] `GET /health` and `GET /`; the live-mode UI build is in `api/static/` (rebuild with `VITE_API_MODE=live npm run build` in `code/frontend`, then copy `dist/.` there)
- [x] `GET /api/samples/{mode}/schema` and `/scenario` (modes `etl`, `pipeline`, `api`, `form`; base config per mode in `samples/<mode>/`)
- [x] `GET /api/catalog` (defect catalog and the 9 profiles, from `defects/data/`)
- [x] `POST /api/schemas/import`: privacy gate first, then `import_schema` (canonical JSON, SQL, JSON Schema, OpenAPI, CSV). Refusals are HTTP 200 `{ok:false, rejection}`; warnings come from the import report
- [x] Scenario to config conversion: UI `Scenario` laid on the mode's base config (pipeline/api sections, distributions and event_date stay from the base config)
- [x] `POST /api/preview/clean` and `/api/preview/defects` (small row count, cell flags from the ledger)
- [x] `POST /api/runs`, `GET /runs/{id}/status`, `POST /runs/{id}/cancel`: background thread, stage-level progress
- [x] `GET /api/runs/{id}` (results), `/report`, `/files/{fileId}`, whole-pack ZIP (`zipUrl`)
- [x] Report keys: the validator's report lacked `requested`, `requested_rows`, `class`, `violations_expected`, `cardinality`; `api/report.py` adds them for the UI (the pack file is unchanged)
- [ ] Row-level progress (rows done / total) from the runner instead of stage names only
- [x] Rerun with SHA-256 comparison (`POST /api/runs/{id}/rerun`, `GET /api/runs/{a}/compare/{b}`) and saved configurations: save, version, clone, delete, download as a file, open a file (req 16, `store/`, `GET/POST /api/configs`)
- [x] API tests in `code/test/app/`

## B. Frontend (`code/frontend/`, Mrudani)

- [x] Import format list: Detect from the file (default), canonical JSON, SQL, JSON Schema, OpenAPI (YAML or JSON) and CSV data dictionary; the client-side privacy check follows the chosen or detected format
- [x] Import report shown after an upload: what was guessed, and what the format could not hold (`ImportReport` in `ImportPanel.tsx`)
- [x] Schema designer: relationship editor (parent, child, key fields, cardinality, optional parent) and rule editor (compare, product, sum of lines, conditional required, minimum age, maximum duration), with validation that mirrors the backend; renaming a field updates the keys and rules that use it (`RelationshipsPanel.tsx`, `RulesPanel.tsx`). Done by us, not Mrudani
- [x] Scenario: distributions per field (uniform, normal, weighted, sequential, skewed) with an editor that offers only the kinds that fit the field's type and checks the settings the way the backend does (`DistributionsPanel.tsx`, `lib/distributions.ts`); the scenario carries them to the config (`api/scenario.py`)
- [x] Parquet removed from the format list, the pre-flight warning, our sample configs and the profile copy; the server never offers or passes it on
- [ ] Defect targeting by record position (req 9)
- [ ] Pipeline and API mode settings (batch windows, endpoint, batch size): the `Scenario` type has no place for them yet
- [x] Config save, load, clone and version (req 16): Save bar on the Scenario step, Saved configurations on the Start page. Not built: a side-by-side diff of two versions
- [x] Rerun button with hash comparison (Validate step); whole-pack ZIP link is in Results. Not built: "copy as curl"
- [ ] Binary downloads (XLSX): `getFile` reads the body as text, so use a download URL for binary files
- [ ] Drop the fixture data from the production build once live mode works (`src/fixtures/sample/`, `fixtureApi.ts`); the build warns about a chunk over 500 kB
- [x] Built UI copied into `code/src/synthforge/api/static/` (committed). Remaining: rebuild it after any frontend change

## C. Samples, packaging, docs

- [ ] Our own fictional samples with a config for **pipeline** and **form** (`samples/pipeline/`, `samples/form/` are empty); the API needs the four base configs
- [ ] Unify the sample folder variables (`SYNTHFORGE_SAMPLES` vs `SYNTHFORGE_SAMPLE_DIR`)
- [ ] Dockerfile (python:3.12-slim, non-root, `EXPOSE 8080`, `/health`, tests run in the image, no internet); `.env.example`; CI
- [ ] `pytest.ini` with `pythonpath = src`
- [ ] README sections, `docs/EVALUATION.md`, architecture diagram, `docs/AI_USAGE_LOG.md`
- [x] Removed the third-party `table-faker/` folder (reference copy only; links in RESEARCH_PAPERS.md point to GitHub)
- [ ] Merge to `main` before the deadline (only `main` counts)

## D. Found while building the API (6 Dec)

- [ ] **Module 4 (rules):** `samples/api/hotel_bookings.canonical.json` (Neha) uses rule types the rules module does not have: `max_duration_days`, `max_sum`, `status_dependent`, `derived_date_diff_days`, `currency_scale`. The API demo uses `hotel_bookings_core.canonical.json` (only `compare`) until they exist
- [x] **Module 2 (defects):** the 8 API-mode bonus defects are built (`ARRAY_DUPLICATE_ITEMS`, `UNKNOWN_FIELD`, `MALFORMED_JSON`, `WRONG_CONTENT_TYPE`, `MISSING_REQUIRED_HEADER`, `IDEMPOTENCY_REPLAY`, `BATCH_SIZE_VIOLATION`, `RESPONSE_CONTRACT_BREAK`): catalog, engine, API runner, validator, 54 tests. Not done: `RESPONSE_CONTRACT_BREAK` variant `derived_mismatch` (needs the derived rule types); envelope defects only on single requests (not batch items)
- [ ] Our own fictional pipeline and form samples: `samples/pipeline/` and `samples/form/` hold interim copies of the organisers' schemas and P03/P05 configs
- [ ] (known limit) The privacy gate blocks CSV *templates* (rows of sample values); only CSV data dictionaries pass, so the template importer is reachable from code only
- [ ] UI "Parquet" and the runner: the runner records unsupported formats in `skipped_formats`; the API does not show this yet

## E. Connected and checked in a browser (6 Dec)

All four modes (ETL, pipeline, API, web form) were driven through the real UI against the live server: sample load, clean preview, scenario, defect preview, generate, results, validate. Each ends PASS with 0 missed and 0 unexplained, with no console errors.

Fixed while connecting: Validate page badge said "fixture" in live mode (`ValidatePage.tsx`); API mode counted valid and invalid cases as separate rows, so the UI blocked its own sample (volume is now the total of both); pipeline partitions all showed the same file name; report lacked `batch_findings`; requested volume ignored planted duplicate rows; the ETL sample ended in FAIL.

Still open: the UI offers Parquet, and the Import dropdown has only canonical JSON and SQL (see B).

Note: on the machine used on 6 Dec the UI test runner's default pool failed to start (`Vitest failed to find the current suite`, even with the code unchanged); `npx vitest run --pool=vmThreads` runs all 181 tests and passes.

Distribution keys: the generator reads `entity.field`, or a bare `field` only in a one-entity schema. `samples/api/config.json` used bare keys in a two-entity schema, so its distributions were silently ignored; they are now `booking_request.<field>`. (The organisers' P04 config has the same bare keys.)

Saved configurations live in `SYNTHFORGE_STORE_DIR` (default: a `synthforge_configs` folder in the system temp directory). In Docker, mount a volume there if they must survive a restart.

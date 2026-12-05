# Integration to-do: frontend and API

Written 6 Dec after merging the UI (`code/frontend/`, branch `mrudani/dev`) into `main` and reviewing it against the plan and the 17 requirements.
Tick items off as they are done. Owner: **5** = UI/API/Docker, **1** = schema and data (importers, generator), others by module.

## A. API (`code/src/synthforge/api/`, FastAPI on port 8080)

Contract the UI expects: `code/frontend/API_INTEGRATION.md` and `src/lib/api/contract.ts`. Errors are `{"error": {"code", "message", "details"}}`.

- [x] `GET /health` and `GET /`; serving the built UI works once `dist/` is copied to `api/static/` (not yet copied)
- [x] `GET /api/samples/{mode}/schema` and `/scenario` (modes `etl`, `pipeline`, `api`, `form`; base config per mode in `samples/<mode>/`)
- [x] `GET /api/catalog` (defect catalog and the 9 profiles, from `defects/data/`)
- [x] `POST /api/schemas/import`: privacy gate first, then `import_schema` (canonical JSON, SQL, JSON Schema, OpenAPI, CSV). Refusals are HTTP 200 `{ok:false, rejection}`; warnings come from the import report
- [x] Scenario to config conversion: UI `Scenario` laid on the mode's base config (pipeline/api sections, distributions and event_date stay from the base config)
- [x] `POST /api/preview/clean` and `/api/preview/defects` (small row count, cell flags from the ledger)
- [x] `POST /api/runs`, `GET /runs/{id}/status`, `POST /runs/{id}/cancel`: background thread, stage-level progress
- [x] `GET /api/runs/{id}` (results), `/report`, `/files/{fileId}`, whole-pack ZIP (`zipUrl`)
- [x] Report keys: the validator's report lacked `requested`, `requested_rows`, `class`, `violations_expected`, `cardinality`; `api/report.py` adds them for the UI (the pack file is unchanged)
- [ ] Row-level progress (rows done / total) from the runner instead of stage names only
- [ ] Rerun with SHA-256 comparison (`POST /api/runs/{id}/rerun`) and config save / clone / version (req 16, `store/`)
- [x] API tests in `code/test/app/`

## B. Frontend (`code/frontend/`, Mrudani)

- [ ] Import format list: add JSON Schema, OpenAPI and CSV (data dictionary or template) next to canonical JSON and SQL (`ImportFormat` in `contract.ts`, `privacy.ts`, `ImportPanel.tsx`)
- [ ] Show the import report: what was guessed and what was left out (`warnings` today; add a `skipped` list)
- [ ] Schema designer: add and edit **relationships** (keys, cardinality, optional parent) and **rules** (compare, derived, conditional, min_age, max duration); today they are only displayed (req 1, 4, 10)
- [ ] Scenario: distributions per field (uniform, normal, weighted, sequential, skewed) (req 5)
- [ ] Scenario: remove **Parquet** from the format list (skipped on purpose, see BUILD_PLAN decision 6 Dec)
- [ ] Defect targeting by record position (req 9)
- [ ] Pipeline and API mode settings (batch windows, endpoint, batch size): the `Scenario` type has no place for them yet
- [ ] Config save, load, clone and version (req 16); config diff
- [ ] Rerun button with hash comparison; whole-pack ZIP link; "copy as curl"
- [ ] Binary downloads (XLSX): `getFile` reads the body as text, so use a download URL for binary files
- [ ] Drop the fixture data from the production build once live mode works (`src/fixtures/sample/`, `fixtureApi.ts`); the build warns about a chunk over 500 kB
- [ ] Copy the built UI into `code/src/synthforge/api/static/` (committed, per plan)

## C. Samples, packaging, docs

- [ ] Our own fictional samples with a config for **pipeline** and **form** (`samples/pipeline/`, `samples/form/` are empty); the API needs the four base configs
- [ ] Unify the sample folder variables (`SYNTHFORGE_SAMPLES` vs `SYNTHFORGE_SAMPLE_DIR`)
- [ ] Dockerfile (python:3.12-slim, non-root, `EXPOSE 8080`, `/health`, tests run in the image, no internet); `.env.example`; CI
- [ ] `pytest.ini` with `pythonpath = src`
- [ ] README sections, `docs/EVALUATION.md`, architecture diagram, `docs/AI_USAGE_LOG.md`
- [ ] Remove the third-party `table-faker/` folder from the repo (reference copy only)
- [ ] Merge to `main` before the deadline (only `main` counts)

## D. Found while building the API (6 Dec)

- [ ] **Module 4 (rules):** `samples/api/hotel_bookings.canonical.json` (Neha) uses rule types the rules module does not have: `max_duration_days`, `max_sum`, `status_dependent`, `derived_date_diff_days`, `currency_scale`. The API demo uses `hotel_bookings_core.canonical.json` (only `compare`) until they exist
- [x] **Module 2 (defects):** the 8 API-mode bonus defects are built (`ARRAY_DUPLICATE_ITEMS`, `UNKNOWN_FIELD`, `MALFORMED_JSON`, `WRONG_CONTENT_TYPE`, `MISSING_REQUIRED_HEADER`, `IDEMPOTENCY_REPLAY`, `BATCH_SIZE_VIOLATION`, `RESPONSE_CONTRACT_BREAK`): catalog, engine, API runner, validator, 54 tests. Not done: `RESPONSE_CONTRACT_BREAK` variant `derived_mismatch` (needs the derived rule types); envelope defects only on single requests (not batch items)
- [ ] Our own fictional pipeline and form samples: `samples/pipeline/` and `samples/form/` hold interim copies of the organisers' schemas and P03/P05 configs
- [ ] The privacy gate blocks CSV *templates* (rows of sample values); only CSV data dictionaries pass, so the template importer is reachable from code only
- [ ] UI "Parquet" and the runner: the runner records unsupported formats in `skipped_formats`; the API does not show this yet

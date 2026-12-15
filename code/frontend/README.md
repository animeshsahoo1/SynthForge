# SynthForge UI (Module 5)

Team handover: see [HANDOVER.md](HANDOVER.md). Backend contract: [API_INTEGRATION.md](API_INTEGRATION.md).

React 18 + TypeScript + Vite 8 + Tailwind CSS 4 + TanStack Query. Guides the nine-step journey:
**1 Start → 2 Schema → 3 Clean Preview → 4 Scenario → 5 Defect Preview → 6 Generate → 7 Results → 8 Validate → 9 Deliver**,
with feedback edges Clean Preview → Schema, Defect Preview → Scenario and Validate → Scenario. Step 9 is optional.

Screenshots of every step: [`showcase/`](../../showcase/) (and a full walkthrough video there).

## Run it

Requires Node 20+.

```bash
cd code/frontend
npm install
npm run dev        # http://localhost:5173 (live mode: start the backend on :8080 first)
```

Rebuild the copy of the UI that the backend serves at http://localhost:8080:

```bash
VITE_API_MODE=live npx vite build --outDir ../src/synthforge/api/static --emptyOutDir
```

| Command | What it does |
|---|---|
| `npm run dev` | Dev server in live mode (set in `.env.development`). Proxies `/api` to the backend at `http://localhost:8080`, so start the backend first. |
| `npm run build` | Type-check, then production build into `dist/`. |
| `npm test` | Vitest (offline): unit, component and end-to-end journey tests for all four modes. |
| `npm run e2e` | Real-browser end-to-end test (system Chrome via playwright-core) of all four modes through the production build. Run `npm run build` first. Screenshots go to `e2e/screens/` (git-ignored); set `E2E_SHOTS` to change it. |
| `npm run e2e:focused` | Real-browser checks of the ER diagram, profile selection and stepper. |
| `npm run typecheck` | `tsc --noEmit` only. |
| `npm run preview` | Serve the production build locally. |

## Data modes: fixture versus live

The UI talks to the backend only through `src/lib/api` (interface in `contract.ts`).

- **Fixture mode** (unit tests, and `VITE_API_MODE=fixture npm run dev`). Uses the organizer sample pack in `src/fixtures/sample/` (fictional data). Nothing is generated or validated by a backend. Every fixture-backed screen says so (a banner, plus "Fixture sample" badges), run progress is labelled *simulated*, and the quality report is the organizer's sample report.
- **Live mode** (`npm run dev`, or `VITE_API_MODE=live` at build time) uses `liveApi.ts` against the endpoints in [API_INTEGRATION.md](API_INTEGRATION.md).

## Behaviour worth knowing

- The step indicator is always visible; later steps are locked until earlier ones are valid, and the locked page says what is missing.
- Step 9, **Deliver** (optional, live mode; `src/features/load/`, one panel per mode plus shared progress parts): sends a finished run where its user would use it; the choices depend on the mode. Full user guide: the root [README](../../README.md#deliver-where-the-data-goes). Every destination is new or separate, so nothing existing is overwritten, and passwords, keys and header values are sent for that one request and never stored.
  - *Relational ETL, Web form*: load the tables into **PostgreSQL** (connection fields or a URL; a new schema `synthforge_<run id>`, `_2`, `_3` … on later loads, one transaction) or a new **SQLite** file. Rows the database refuses (planted key, null, length or type defects) are kept with the reason in `_synthforge_rejected_rows`; foreign keys are added `NOT VALID`.
  - *Pipeline events*: a **landing zone**, either a folder on the server machine or an **S3** bucket (AWS or S3-compatible such as MinIO), keeping the `ingest_date=/hour=` layout and `_checkpoints.jsonl`, under a `<run id>` folder; or a **Kafka** replay: batches in time order (optional delay between them), one message per event as written, keyed by its id, with headers for run, ingest date, hour and checkpoint; checkpoint records follow on their own topic, ordered per stream. A missing batch is never sent, so consumers meet the planted problems as in production.
  - *API payloads*: **replay** every request (bodies exactly as generated, malformed JSON included, plus the user's headers such as `Authorization`) against the user's API and report expected versus actual status per case: pass, bad request accepted, good request refused, server error, different status, no answer.
  - Backend: `code/src/synthforge/api/dbload.py` (`POST /api/db/test`, `POST /api/runs/{id}/load`) and `deliver.py` (`POST /api/deliver/test`, `POST /api/runs/{id}/deliver`, `GET /api/deliveries/{id}`, `POST /api/deliveries/{id}/cancel`); drivers `psycopg`, `boto3`, `confluent-kafka`. On a shared deployment, restrict which folders and hosts the server may deliver to.
- Your draft (mode, schema, scenario, confirmations, and where step 9 last delivered) is kept per browser tab in `sessionStorage` (`synthforge.draft.v1`), so back navigation and refresh keep it and a new tab starts empty. Passwords and keys from step 9 are never put in it. Editing the schema or scenario discards confirmations and any run after that point. "Start over" clears everything.
- Uploads accept definitions only; the privacy gate refuses INSERT/COPY/VALUES, credentials, confidential labels, dataset-like JSON and files over 1 MB, and shows the reason. The backend remains authoritative.
- Scenario: numbered groups (Shape the data, Plant defects, Output and save); defect rules as compact rows, first 8 shown and the rest scrolling; the defect catalog opens as a side drawer with search, class filter and *Add rule*; a live budget grouped by entity, with per-entity overrides underlined.
- Results and Validate: downloads show the first 9 files and scroll; Validate shows **Planted** (generator coverage: rows planted out of rows requested) next to precision and recall (detection of what was planted).
- Layout: a dark console rail on the left (brand, the nine-step journey as a vertical timeline, mode, controls) that becomes a top bar on narrow screens; each step has an editorial header and a sticky Back/Continue bar. Light theme by default, dark toggle in the rail. Design tokens live in `src/styles/index.css` ("Proof Sheet": warm paper workspace, one violet accent for where you are, record-class colours used only for meaning). Fonts are Instrument Serif (titles and big figures), Geist and Geist Mono, all bundled from npm. Inline SVG icons, hash router, no network calls except `/api` in live mode.

## Layout

```
src/app/        Shell, router, StepFrame (step chrome, back / feedback / next)
src/features/   one folder per step (start, schema, clean, scenario, defects, generate, results, validate, load = step 9 Deliver) + AboutPage
src/components/ UI primitives (Button, Input/Select incl. quiet variant, Drawer, Dialog, Tabs, StatStrip), DataTable (highlighted cells), Stepper, feedback states, useRowCap (show first N rows, scroll the rest)
src/lib/        api/ (contract, fixtureApi, liveApi), types (zod), budget maths, validation, privacy gate
src/state/      draft store and step gating
src/fixtures/   organizer sample pack (temporary)
```

## Known limitations

- Fixture mode cannot import SQL DDL, preview custom rules, generate, rerun or deliver; those need the backend.
- The relationship view is a dependency-free SVG diagram plus a table (no drag-and-drop graph editing).
- No command palette or performance view yet.
- API replay compares status codes only, not response bodies against the response contract.
- The backend's copy in `code/src/synthforge/api/static/` is only as new as its last rebuild (command above).

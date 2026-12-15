# SynthForge UI: handover (Module 5)

Branch `mrudani/dev`, folder `code/frontend/`. Everything below was verified on the commit that contains this file.

## 1. Set up and run

Requires Node 20+ and (for browser tests only) Google Chrome.

```bash
cd code/frontend
npm install
npm run dev            # http://localhost:5173  (live mode: start the backend on :8080 first)
VITE_API_MODE=fixture npm run dev   # bundled organizer samples, no backend needed
npm run build          # type-check + production build into dist/
npm test               # unit and component tests (jsdom, offline)
npm run typecheck
npm run e2e            # real-browser test of all four modes (run `npm run build` first)
npm run e2e:focused    # real-browser test of the ER diagram, profile selection, stepper
```

Connect to the backend (the dev server already does, through `.env.development`):

```bash
VITE_API_MODE=live VITE_API_BASE_URL=http://host:8080/api npm run build   # absolute base URL
VITE_API_MODE=live npx vite build --outDir ../src/synthforge/api/static --emptyOutDir   # the copy FastAPI serves
```

## 2. Configuration

| Variable | Default | Meaning |
|---|---|---|
| `VITE_API_MODE` | `fixture` (but `live` for `npm run dev`, via `.env.development`) | `fixture` = organizer sample data bundled in `src/fixtures/sample/`; `live` = HTTP backend |
| `VITE_API_BASE_URL` | `/api` | Backend API base URL (no trailing slash needed) |
| `VITE_API_TIMEOUT_MS` | `30000` | Per-request timeout |

Vite dev proxy: `/api` to `http://localhost:8080` (`vite.config.ts`). Build output `dist/` uses relative asset paths (`base: './'`) and a hash router, so FastAPI can serve `dist/index.html` at `/` with no catch-all route. The backend serves a live-mode build from `code/src/synthforge/api/static/`; rebuild it with the command in section 1 after UI changes.

## 3. Backend integration (what to implement)

All network code is in `src/lib/api/liveApi.ts`. The `routes` table at the top lists every path; `contract.ts` holds the TypeScript types the UI expects. Full endpoint table and shapes: [API_INTEGRATION.md](API_INTEGRATION.md). Summary:

| Call | Request | Response |
|---|---|---|
| `GET /api/samples/{mode}/schema` and `/scenario` | mode: `etl` `pipeline` `api` `form` | canonical schema / default scenario |
| `GET /api/catalog` | | `{ catalog_version, defects[], profiles[] }` |
| `POST /api/schemas/import` | `{ name, text, format }` | `{ ok:true, schema, warnings }` or `{ ok:false, rejection:{ code, message, location?, rule } }` (HTTP 200) |
| `POST /api/preview/clean` and `/preview/defects` | `{ mode, schema, scenario }` | tables with per-cell flags, `findings[]`, `counts` |
| `POST /api/runs` | same | `{ runId, startedAt? }` |
| `GET /api/runs/{id}/status` | | `{ runId, state, progress, stages[], rowsDone, rowsTotal, elapsedMs }` |
| `POST /api/runs/{id}/cancel` | | empty |
| `POST /api/db/test`, `POST /api/runs/{id}/load` | `{ target }` | step 9 database load (PostgreSQL, SQLite) |
| `POST /api/deliver/test`, `POST /api/runs/{id}/deliver`, `GET /api/deliveries/{id}`, `POST /api/deliveries/{id}/cancel` | `{ target }` | step 9 delivery (folder, S3, Kafka, API replay) as a background job |
| `GET /api/runs/{id}` | | results: summary, manifest, files, tables, ledger, inventory, `zipUrl?` |
| `GET /api/runs/{id}/report` | | quality report (same keys as the organizer sample) |
| `GET /api/runs/{id}/files/{fileId}` | | `{ filename, mime, content }` JSON, or the raw file with `Content-Disposition` |

Rules the UI relies on: errors are HTTP status plus `{ "error": { "code", "message", "details" } }` (422/400 shown as validation, 404 not found, others server). The adapter checks the shape of catalog, schema, run status and report responses and reports a mismatch as an error. Responses from the live adapter are stamped `source: 'live'`, which removes the fixture banners. The backend must apply the same budget rule as the UI (round half up; precedence rule, entity, dataset, profile) and its privacy gate is authoritative. If your paths or field names differ, edit `routes` and the small adapters in `liveApi.ts`; no screen changes.

Test the adapter: `npm test` (`src/lib/__tests__/liveApi.test.ts` uses a stubbed `fetch` and checks the live adapter implements every method the fixture one does).

## 4. Implemented

- Nine-step journey (Start, Schema, Clean Preview, Scenario, Defect Preview, Generate, Results, Validate, Deliver), persistent journey rail, feedback edges, step gating with reasons, draft kept per tab in `sessionStorage` (`synthforge.draft.v1`).
- Schema: canonical JSON / SQL DDL upload with the privacy gate and explained refusals, bundled sample, visual designer (all field types, constraints, nested objects, arrays), live validation.
- Clean Preview: valid sample rows, interactive Chen-notation ER diagram (below), relationship table.
- Scenario: profiles (choosing one changes only the dataset percentages and keeps your rules), volumes, seed, dates, distributions, per-entity mix overrides, catalog-driven defect rules (count or percent) with a searchable catalog drawer, formats, round-half-up budget grouped by entity, pre-flight warnings.
- Defect Preview: highlighted cells (class colour plus icon plus tooltip with original value, injected value and expected check), counts, class filter, batch-level findings.
- Generate (start, cancel, polling, stages, aria-live), Results (data viewer, downloads, manifest, answer-key ledger, boundary pairs for web form, batch strip for pipeline), Validate (verdict, planted coverage, precision and recall, planted vs caught, volume, checks, integrity, rules, batch findings).
- Deliver (step 9, `src/features/load/`): PostgreSQL / SQLite load for Relational ETL and Web Forms; folder, S3 or Kafka for Pipeline Events; replay against the user's API for API Payloads. See the root README, "Deliver: where the data goes".
- "How it works" page. Light and dark themes, responsive down to 360 px, keyboard accessible.

**Chen ER diagram** (`src/features/clean/ChenDiagram.tsx`, layout in `chenLayout.ts`): rectangles are entities, diamonds are relationships, ovals are attributes; click or press Enter on an entity to expand or collapse its attributes (or Expand all); primary keys are underlined, foreign keys (from each relationship's `child_key`) are dashed and tagged `FK → parent`; cardinalities appear at both ends (1, N, M, and 0..1 for an optional parent). It is generated from the schema, so edits on the Schema step change it. Wheel or +/- buttons zoom, drag or arrow keys pan, Fit to view recentres. No layout library.

**21st.dev**: the Stepper's marker-and-connector structure is adapted from "Steps" by adit-firdaus (https://21st.dev/@adit-firdaus/components/steps) and the empty state from "Empty State" by serafimcloud (https://21st.dev/@serafimcloud/components/empty-state). Both were rewritten with this project's tokens and inline SVG icons, so no new runtime dependency was added. Only generic search text was sent to 21st.dev; no project content.

## 5. Fixture mode

`src/fixtures/sample/` is a copy of the approved organizer ZIP (fictional data, nothing else). In fixture mode nothing is generated or validated: previews and results are the organizer packs P01 to P05 filtered by your scenario, run progress is labelled simulated, and the Validate report is the organizer's sample. Screens say so. Remove the folder and `fixtureApi.ts` once the backend is the only source (the Start page also imports `MODES` from it).

## 6. Test status at handover

- Last full run (15 December 2026, before step 9): `npm run typecheck`, `npm test` (251 tests), `npm run build` pass; `npm run e2e` (94 steps across ETL, pipeline, API, web form, responsive widths, theme) and `npm run e2e:focused` (8 checks) pass with no console errors.
- Step 9 made the journey nine steps; the three step-count assertions were updated but the suites were not re-run. Step 9 itself was checked by hand against the live backend and real PostgreSQL, Kafka, S3-compatible and HTTP targets.
- Not covered: other browsers, real devices, a real backend, screen-reader testing.

## 7. Known limitations

- Fixture mode cannot import SQL DDL, preview custom rules or truly generate or validate. Live mode needs the backend endpoints above.
- No performance view or command palette. API replay compares status codes, not response bodies.
- The ER diagram has no drag-to-move nodes and auto-layout can overlap labels when many attributes of neighbouring entities are open; use Fit, zoom, or collapse some entities.
- The e2e scripts need Chrome installed (`playwright-core` drives the system Chrome; nothing is downloaded).
- The backend's static copy of the UI is only as new as its last rebuild.

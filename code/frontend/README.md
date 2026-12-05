# SynthForge UI (Module 5)

Team handover: see [HANDOVER.md](HANDOVER.md). Backend contract: [API_INTEGRATION.md](API_INTEGRATION.md).

React 18 + TypeScript + Vite + Tailwind. Guides the eight-step journey:
**1 Start → 2 Schema → 3 Clean Preview → 4 Scenario → 5 Defect Preview → 6 Generate → 7 Results → 8 Validate**,
with feedback edges Clean Preview → Schema, Defect Preview → Scenario and Validate → Scenario.

## Run it

Requires Node 20+.

```bash
cd code/frontend
npm install
npm run dev        # http://localhost:5173
```

| Command | What it does |
|---|---|
| `npm run dev` | Dev server. Proxies `/api` to `http://localhost:8080` (used in live mode). |
| `npm run build` | Type-check, then production build into `dist/`. |
| `npm test` | Vitest (offline): unit, component and end-to-end journey tests for all four modes. |
| `npm run e2e` | Real-browser end-to-end test (system Chrome via playwright-core) of all four modes through the production build. Run `npm run build` first. Screenshots go to `e2e/screens/` (git-ignored); set `E2E_SHOTS` to change it. |
| `npm run e2e:focused` | Real-browser checks of the ER diagram, profile selection and stepper. |
| `npm run typecheck` | `tsc --noEmit` only. |
| `npm run preview` | Serve the production build locally. |

## Data modes: fixture versus live

The UI talks to the backend only through `src/lib/api` (interface in `contract.ts`).

- **Fixture mode (default).** Uses the organizer sample pack in `src/fixtures/sample/` (fictional data). Nothing is generated or validated by a backend. Every fixture-backed screen says so (a banner, plus "Fixture sample" badges), run progress is labelled *simulated*, and the quality report is the organizer's sample report.
- **Live mode.** `VITE_API_MODE=live npm run dev` (or at build time) uses `liveApi.ts` against the endpoints in [API_INTEGRATION.md](API_INTEGRATION.md).

## Behaviour worth knowing

- The eight-step indicator is always visible; later steps are locked until earlier ones are valid, and the locked page says what is missing.
- Your draft (mode, schema, scenario, confirmations) is kept in `localStorage` (`synthforge.draft.v1`) so back navigation and refresh keep it. Editing the schema or scenario discards confirmations and any run after that point. "Start over" clears everything.
- Uploads accept definitions only; the privacy gate refuses INSERT/COPY/VALUES, credentials, confidential labels, dataset-like JSON and files over 1 MB, and shows the reason. The backend remains authoritative.
- Light theme by default, dark toggle in the header. System fonts, inline SVG icons, hash router, no network calls except `/api` in live mode.

## Layout

```
src/app/        Shell, router, StepFrame (step chrome, back / feedback / next)
src/features/   one folder per step (start, schema, clean, scenario, defects, generate, results, validate) + AboutPage
src/components/ UI primitives, DataTable (highlighted cells), Stepper, feedback states
src/lib/        api/ (contract, fixtureApi, liveApi), types (zod), budget maths, validation, privacy gate
src/state/      draft store and step gating
src/fixtures/   organizer sample pack (temporary)
```

## Known limitations

- Fixture mode cannot import SQL DDL, preview custom rules, or generate; those need the backend.
- The Results ZIP and live rerun/hash-compare need backend endpoints.
- The relationship view is a dependency-free SVG diagram plus a table (no drag-and-drop graph editing).
- No saved-configuration management, command palette or performance view yet.
- The built UI is not yet copied to `code/src/synthforge/api/static/` (that is a backend folder and needs the team's approval).

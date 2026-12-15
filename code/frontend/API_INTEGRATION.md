# API integration guide (for the backend)

The UI is written against `SynthForgeApi` in `src/lib/api/contract.ts`. `src/lib/api/liveApi.ts` implements it over HTTP with the endpoints below, all implemented by the backend in `code/src/synthforge/api/app.py`. Live mode is the default for `npm run dev` (`.env.development`); builds select it with `VITE_API_MODE=live` (base URL `VITE_API_BASE_URL`, timeout `VITE_API_TIMEOUT_MS`; see HANDOVER.md). In dev, Vite proxies `/api` to `http://localhost:8080`; in production FastAPI serves the built UI from `code/src/synthforge/api/static/` and `/api` on the same origin.

Conventions: JSON; errors use HTTP status plus `{ "error": { "code": string, "message": string, "details"?: any } }`; the ledger sentinels `<null>` and `<absent>` pass through unchanged.

| Method and path | Request | Response (TypeScript type in `contract.ts` / `types.ts`) |
|---|---|---|
| `GET /api/samples/{mode}/schema` | `mode` is `etl`, `pipeline`, `api` or `form` | `CanonicalSchema` |
| `GET /api/samples/{mode}/scenario` | | `Scenario` (default configuration for the mode) |
| `GET /api/catalog` | | `{ catalog_version, defects: DefectSpec[], profiles: Profile[] }` |
| `POST /api/schemas/import` | `{ name, text, format: "canonical_json" \| "sql_ddl" }` | `{ ok: true, schema, warnings[] }` or `{ ok: false, rejection: { code, message, location?, rule } }`. Rejections are a normal 200 result, not an HTTP error. `rule` is one of `definitions-only`, `no-credentials`, `no-confidential-labels`, `upload-size-limit`, or a parse rule. |
| `POST /api/preview/clean` | `{ mode, schema, scenario }` | `CleanPreview` (valid rows only) |
| `POST /api/preview/defects` | same | `DefectPreview`: tables with per-cell `CellFlag` (each table carries the first 100 rows plus every flagged row, so the UI can show "All rows" or only flagged ones; entities with nothing planted are left out), `findings[]` for defects with no row, `counts` |
| `POST /api/runs` | same | `RunHandle { runId, startedAt }` |
| `GET /api/runs/{id}/status` | | `RunStatus` (`state`, `progress` 0..1, `stages[]`, `rowsDone`, `rowsTotal`, `elapsedMs`, `simulated: false`) |
| `POST /api/runs/{id}/cancel` | `{}` | 204 or `{}` |
| `GET /api/runs/{id}` | | `RunResults` (summary, manifest, files, tables with flags, ledger, inventory, `zipUrl?`) |
| `GET /api/runs/{id}/report` | | `QualityReport` (same keys as the organizer `quality_report.json`) |
| `GET /api/runs/{id}/files/{fileId}` | | `FileContent { filename, mime, content }` |
| `POST /api/runs/{id}/rerun` | `{ seed? }` | `RerunResult { runId, startedAt, rerunOf, varied }` |
| `GET /api/runs/{a}/compare/{b}` | | `RunComparison` (SHA-256 per file, `identical`) |
| `GET /api/configs` | | `{ configs: ConfigSummary[] }` |
| `POST /api/configs` | `{ id?, name, mode, schema, scenario, note? }` | `SaveConfigResult` (new configuration, or a new version of `id`) |
| `GET /api/configs/{id}?version=` | | `SavedConfig` |
| `GET /api/configs/{id}/versions` | | `{ versions: ConfigVersionInfo[] }` |
| `POST /api/configs/{id}/clone` | `{ name?, version? }` | `SaveConfigResult` |
| `DELETE /api/configs/{id}` | | empty |
| `POST /api/configs/import` | `{ text }` | `ConfigImportResult` |
| `POST /api/db/test` | `{ target: DbTarget }` | `DbTestResult { ok, server, database, user?, canCreateSchema?, message? }`; 400 with a readable message if it cannot connect |
| `POST /api/runs/{id}/load` | `{ target: DbTarget }` | `DbLoadResult { kind, database, schema, tables[{ entity, rows, loaded, refused, reasons[] }], refused, notes[], query, elapsedMs }` |
| `POST /api/deliver/test` | `{ target: DeliveryTarget }` | `{ ok, message }`; 400 with a readable message if unreachable |
| `POST /api/runs/{id}/deliver` | `{ target: DeliveryTarget }` | `{ deliveryId }`; 400 if the target does not fit the run's mode |
| `GET /api/deliveries/{id}` | | `DeliveryStatus { state, done, total, message, elapsedMs, result }` (poll every 500 ms while `running`) |
| `POST /api/deliveries/{id}/cancel` | `{}` | `{}` |

Step 9 targets (`contract.ts`): `DbTarget` is `{ kind: 'postgres', url? or host/port/database/user/password/sslmode }` or `{ kind: 'sqlite', path }`. `DeliveryTarget` is `folder { path }`, `s3 { bucket, prefix?, endpoint?, region?, accessKey?, secretKey? }`, `kafka { bootstrap, topic, checkpointsTopic?, delayMs?, security?, mechanism?, username?, password? }` (Pipeline Events) or `http { baseUrl, headers?[{ name, value }], timeoutMs?, includeBatch?, verifyTls? }` (API Payloads). Secrets travel with the one request and are never stored or echoed back.

## Shapes the UI relies on

- **Cell flags.** For each flagged cell the UI needs `ledgerId`, `class` (`bad` / `anomaly` / `boundary_valid`), `defectId`, `defectName`, `field`, `original`, `injected`, `expectedCheck`, and `explanation` (shown in the tooltip). Row-level problems (duplicate key) go in `rowFlags`. Defects with no row (missing batch, removed parent) go in `findings`.
- **Scenario.** `profileId`, `seed` (string), `volume` per entity, dataset `badPct`/`anomalyPct`/`boundaryPct`, optional `entityMix` overrides, `defects[]` (`id`, `defectId`, `entity`, `field?`, `count?`, `pct?`), `formats[]`, `dateFrom`, `dateTo`. The UI previews the budget with round-half-up; the backend should apply the same rule and precedence (rule, entity, dataset, profile) and reject plans that put more deliberate rows than rows exist.
- **Run progress.** `stages` use ids in pipeline order (import, generate, inject, write, validate); `state` is `pending`, `active`, `done` or `failed`. The UI polls every 500 ms while `running`.
- **Privacy.** The UI pre-checks uploads, but the server gate is authoritative and must return the rule and location for refusals.
- **Quality report.** Keys as in the sample: `summary`, `volume`, `defects_by_type`, `checks`, `referential_integrity`, `rule_conformance`, `batch_findings?`, `reproducibility`.

## Not yet covered

Custom-rule preview, performance figures, and comparing replayed API response bodies with the response contract (step 9 compares status codes).

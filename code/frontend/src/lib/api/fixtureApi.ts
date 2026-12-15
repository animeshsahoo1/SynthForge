/**
 * TEMPORARY fixture-backed implementation of SynthForgeApi.
 * Data comes from the organizer-provided UC08_SynthForge_Sample_Data.zip (copied to src/fixtures/sample).
 * It does NOT generate or validate anything: it re-presents the organizers' sample packs.
 * Replace with liveApi.ts by setting VITE_API_MODE=live once the backend contract is confirmed.
 */
import {
  CanonicalSchemaZ, CatalogZ, ManifestZ, ProfileZ, QualityReportZ,
  type CanonicalSchema, type Catalog, type DefectSpec, type LedgerRow, type Manifest, type Profile, type QualityReport,
} from '../types';
import { privacyGate } from '../privacy';
import { pctFor } from '../budget';
import { ApiError } from './errors';
import { flatten, parseCsvObjects } from './csv';
import type {
  CellFlag, CleanPreview, ConfigImportResult, ConfigOrigin, ConfigSummary, DistributionRule, SaveConfigRequest, SaveConfigResult, SavedConfig, DefectPreview, Finding, ImportFormat, ImportRequest, ImportResult, ModeId, ModeInfo,
  PreviewRequest, PreviewRow, PreviewTable, ResultFile, RunHandle, RunResults, RunStage, RunStatus, Scenario, SynthForgeApi,
} from './contract';

const loaders = import.meta.glob('../../fixtures/sample/**/*', { query: '?raw', import: 'default' }) as Record<string, () => Promise<string>>;

async function raw(rel: string): Promise<string> {
  const key = Object.keys(loaders).find((k) => k.endsWith(`/fixtures/sample/${rel}`));
  if (!key) throw new ApiError('not-found', `Fixture not found: ${rel}`);
  return loaders[key]!();
}
const json = async <T = unknown>(rel: string): Promise<T> => JSON.parse(await raw(rel)) as T;
const cache = new Map<string, Promise<unknown>>();
const memo = <T,>(k: string, f: () => Promise<T>): Promise<T> => {
  if (!cache.has(k)) cache.set(k, f());
  return cache.get(k) as Promise<T>;
};

interface PackDef { pack: string; cleanPack: string; schema: string; entities: string[]; mainEntity: string }
const PACKS: Record<ModeId, PackDef> = {
  etl: { pack: 'P02_retail_orders_mixed_quality', cleanPack: 'P01_retail_orders_valid', schema: 'schemas/relational_etl/retail_orders.canonical.json', entities: ['suppliers', 'products', 'customers', 'loyalty_accounts', 'orders', 'order_items'], mainEntity: 'orders' },
  pipeline: { pack: 'P03_shipment_events_pipeline', cleanPack: 'P03_shipment_events_pipeline', schema: 'schemas/event_pipeline/shipment_event.v1.canonical.json', entities: ['shipment_events'], mainEntity: 'shipment_events' },
  api: { pack: 'P04_appointments_api_negative', cleanPack: 'P04_appointments_api_negative', schema: 'schemas/api_contract/appointments.canonical.json', entities: ['appointment_request'], mainEntity: 'appointment_request' },
  form: { pack: 'P05_event_registration_boundary', cleanPack: 'P05_event_registration_boundary', schema: 'schemas/web_form/event_registration.canonical.json', entities: ['registrations'], mainEntity: 'registrations' },
};
const HOURS = ['00', '01', '02', '03', '04', '06', '07', '08', '09', '10', '11'];

/** Demo-mode store for saved configurations: kept in the browser, with the same rules as the server's (versions, clone, file). */
const STORE_KEY = 'synthforge.configs.v1';
type Store = Record<string, SavedConfig[]>;
const readStore = (): Store => { try { return JSON.parse(localStorage.getItem(STORE_KEY) ?? '{}') as Store; } catch { return {}; } };
const writeStore = (s: Store) => { try { localStorage.setItem(STORE_KEY, JSON.stringify(s)); } catch { /* storage full or unavailable */ } };
const fnv = (text: string): string => { let h = 0x811c9dc5; for (let i = 0; i < text.length; i++) { h ^= text.charCodeAt(i); h = Math.imul(h, 0x01000193) >>> 0; } return h.toString(16).padStart(8, '0'); };
const hashOf = (mode: string, schema: unknown, scenario: unknown) => fnv(JSON.stringify({ mode, schema, scenario }));
const newId = () => `cfg-${Math.random().toString(16).slice(2, 10).padEnd(8, '0')}`;
const origin = (c: SavedConfig): ConfigOrigin => ({ id: c.id, version: c.version, name: c.name });
const summaryOf = (versions: SavedConfig[]): ConfigSummary => {
  const c = versions[versions.length - 1]!;
  return { id: c.id, name: c.name, mode: c.mode, version: c.version, versions: versions.length, updated_at: c.created_at, note: c.note, parent: c.parent, entities: c.schema.entities.map((e) => e.name) };
};
function storeSave(req: SaveConfigRequest, parent: ConfigOrigin | null = null, note = ''): SaveConfigResult {
  const name = req.name.trim();
  if (!name) throw new ApiError('validation', 'Give the configuration a name.', 'bad-config');
  if (name.length > 80) throw new ApiError('validation', 'The name is longer than 80 characters.', 'bad-config');
  const store = readStore();
  const hash = hashOf(req.mode, req.schema, req.scenario);
  const prior = req.id ? store[req.id] : undefined;
  if (req.id && !prior) throw new ApiError('not-found', `No saved configuration ${req.id}.`, 'config-not-found');
  if (prior) {
    const latest = prior[prior.length - 1]!;
    if (latest.hash === hash && latest.name === name) return { id: latest.id, name, version: latest.version, unchanged: true };
  }
  const id = req.id ?? newId();
  const version = (prior?.length ?? 0) + 1;
  const record: SavedConfig = { id, name, mode: req.mode, version, created_at: new Date().toISOString().slice(0, 19) + 'Z', note: (req.note ?? note).slice(0, 200),
    parent: prior ? prior[0]!.parent : parent, hash, schema: structuredClone(req.schema), scenario: structuredClone(req.scenario) };
  store[id] = [...(prior ?? []), record];
  writeStore(store);
  return { id, name, version, unchanged: false };
}
const storeGet = (id: string, version?: number): SavedConfig => {
  const versions = readStore()[id];
  if (!versions?.length) throw new ApiError('not-found', `No saved configuration ${id}.`, 'config-not-found');
  const found = version ? versions.find((v) => v.version === version) : versions[versions.length - 1];
  if (!found) throw new ApiError('not-found', `${id} has no version ${version}.`, 'version-not-found');
  return found;
};

export const MODES: ModeInfo[] = [
  { id: 'etl', title: 'Relational ETL', tagline: 'Related tables with defects planted', description: 'Multi-entity relational data (suppliers to order lines) with preserved keys and relationships, then deliberately broken.', outputs: ['One file per table', 'Anomaly ledger', 'Referential-integrity report'], recordNoun: 'rows' },
  { id: 'pipeline', title: 'Pipeline events', tagline: 'Partitioned batches with arrival problems', description: 'Hourly batches with checkpoint ids, a missing batch, duplicates, late events, volume spikes and schema drift.', outputs: ['Partitioned event files', 'Checkpoint log', 'Batch-level findings'], recordNoun: 'events' },
  { id: 'api', title: 'API payloads', tagline: 'Valid and invalid requests with expected outcomes', description: 'Request bodies with exactly one defect each, expected status codes and error paths, batch and contract cases.', outputs: ['Requests and responses', 'Expected validation outcomes', 'Batch (207) cases'], recordNoun: 'cases' },
  { id: 'form', title: 'Web form', tagline: 'Boundary values just inside and just outside limits', description: 'Form submissions at the edge of every limit, plus cross-field rule violations such as minimum age.', outputs: ['Submissions with boundary cases', 'Must-pass vs must-fail ledger', 'Rule conformance'], recordNoun: 'submissions' },
];

const readLedger = (mode: ModeId): Promise<LedgerRow[]> =>
  memo(`ledger:${mode}`, async () => {
    const rows = parseCsvObjects(await raw(`packs/${PACKS[mode].pack}/anomaly_ledger.csv`));
    return rows.map((r) => ({
      ledger_id: r.ledger_id!, config_rule_id: r.config_rule_id!, case_class: r.case_class!, defect_id: r.defect_id!,
      entity: r.entity!, record_ref: r.record_ref!, record_position: r.record_position!, field: r.field!,
      original_value: r.original_value!, injected_value: r.injected_value!, expected_check: r.expected_check!, notes: r.notes!,
    }));
  });

const schemaOf = (mode: ModeId): Promise<CanonicalSchema> =>
  memo(`schema:${mode}`, async () => CanonicalSchemaZ.parse(await json(PACKS[mode].schema)));
const catalogOf = (): Promise<Catalog> => memo('catalog', async () => CatalogZ.parse(await json('config/defect_catalog.json')));
const profilesOf = (): Promise<Profile[]> =>
  memo('profiles', async () => Promise.all(['valid', 'boundary', 'negative', 'mixed_quality', 'sparse', 'high_volume', 'anomaly_rich', 'schema_drift', 'custom'].map(async (p) => ProfileZ.parse(await json(`config/profiles/${p}.json`)))));
const reportOf = (mode: ModeId): Promise<QualityReport> => memo(`report:${mode}`, async () => QualityReportZ.parse(await json(`packs/${PACKS[mode].pack}/quality_report.json`)));
const manifestOf = (mode: ModeId): Promise<Manifest> => memo(`manifest:${mode}`, async () => ManifestZ.parse(await json(`packs/${PACKS[mode].pack}/manifest.json`)));

type Row = Record<string, string>;
interface Loaded { columns: string[]; rows: Row[] }

async function loadRows(pack: string, mode: ModeId, entity: string): Promise<Loaded> {
  const rows: Row[] = [];
  if (mode === 'etl') {
    for (const o of await json<Record<string, unknown>[]>(`packs/${pack}/data/${entity}.json`)) rows.push(flatten(o));
  } else if (mode === 'pipeline') {
    for (const h of HOURS) {
      const lines = (await raw(`packs/${pack}/data/hour=${h}.jsonl`)).split('\n').filter(Boolean);
      lines.forEach((l, i) => rows.push({ ...flatten(JSON.parse(l)), _batch: `hour=${h}`, _line: String(i + 1) }));
    }
  } else if (mode === 'api') {
    const outcomes = new Map(parseCsvObjects(await raw(`packs/${pack}/data/expected_validation_outcomes.csv`)).map((o) => [o.case_id!, o]));
    for (const l of (await raw(`packs/${pack}/data/requests.jsonl`)).split('\n').filter(Boolean)) {
      const r = JSON.parse(l) as { case_id: string; case_class: string; request: { method: string; path: string; body: unknown } };
      const o = outcomes.get(r.case_id);
      rows.push({ case_id: r.case_id, case_class: r.case_class, expected_status: o?.expected_status ?? '', expected_errors: o?.expected_errors ?? '', ...flatten(r.request.body) });
    }
  } else {
    for (const o of await json<Record<string, unknown>[]>(`packs/${pack}/data/registrations.json`)) rows.push(flatten(o));
  }
  const columns: string[] = [];
  const seen = new Set<string>();
  for (const r of rows) for (const k of Object.keys(r)) if (!seen.has(k) && !k.startsWith('_')) { seen.add(k); columns.push(k); }
  return { columns, rows };
}

const keyFieldsOf = (schema: CanonicalSchema, mode: ModeId, entity: string): string[] => {
  if (mode === 'api') return ['case_id'];
  return schema.entities.find((e) => e.name === entity)?.primary_key ?? [schema.entities[0]!.fields[0]!.name];
};

function makeFlag(l: LedgerRow, spec: DefectSpec | undefined): CellFlag {
  const cls = l.case_class === 'anomaly' ? 'anomaly' : l.case_class === 'boundary_valid' ? 'boundary_valid' : 'bad';
  const name = spec?.name ?? l.defect_id;
  const change = l.field && (l.original_value || l.injected_value) ? ` ${l.original_value || '<empty>'} → ${l.injected_value || '<empty>'}.` : '';
  const outcome = spec?.expected_outcome ?? spec?.description ?? '';
  const check = l.expected_check && l.expected_check !== 'none' ? ` Expected check: ${l.expected_check}.` : cls === 'boundary_valid' ? ' Must pass validation.' : '';
  return {
    ledgerId: l.ledger_id, class: cls, defectId: l.defect_id, defectName: name, field: l.field,
    original: l.original_value, injected: l.injected_value, expectedCheck: l.expected_check,
    explanation: `${name}.${change} ${outcome}${check}${l.notes ? ` Note: ${l.notes}` : ''}`.replace(/\s+/g, ' ').trim(),
  };
}

interface Built { tables: PreviewTable[]; findings: Finding[]; flaggedKeys: Map<string, Set<string>> }

/** Match ledger rows to data rows. Unmatched ledger rows become findings (batch-level, removed parent...). */
async function build(mode: ModeId, pack: string, ledger: LedgerRow[], opts: { onlyFlagged: boolean; onlyClean: boolean }): Promise<Built> {
  const schema = await schemaOf(mode);
  const catalog = await catalogOf();
  const specs = new Map(catalog.defects.map((d) => [d.defect_id, d]));
  const tables: PreviewTable[] = [];
  const findings: Finding[] = [];
  const flaggedKeys = new Map<string, Set<string>>();
  for (const entity of PACKS[mode].entities) {
    const { columns, rows: raws } = await loadRows(pack, mode, entity);
    const keyFields = keyFieldsOf(schema, mode, entity);
    const keyOf = (r: Row) => keyFields.map((k) => r[k] ?? '').join('|');
    const index = new Map<string, number[]>();
    raws.forEach((r, i) => { const k = keyOf(r); index.set(k, [...(index.get(k) ?? []), i]); });
    const rows: PreviewRow[] = raws.map((r, i) => ({ key: keyOf(r), position: i + 1, cells: { ...r }, flags: {}, rowFlags: [] }));
    const cols = [...columns];
    for (const l of ledger.filter((x) => x.entity === entity)) {
      const flag = makeFlag(l, specs.get(l.defect_id));
      let idx = -1;
      const pos = l.record_position;
      if (/^\d+$/.test(pos) && rows[Number(pos) - 1]?.key === l.record_ref) idx = Number(pos) - 1;
      else if (pos.includes(':')) {
        const line = pos.split(':').pop();
        const hour = /hour=\d+/.exec(pos)?.[0];
        idx = raws.findIndex((r) => r._line === line && (!hour || r._batch === hour) && keyOf(r) === l.record_ref);
      }
      if (idx < 0) { const c = index.get(l.record_ref); if (c?.length) idx = c[c.length - 1]!; }
      if (idx < 0) {
        findings.push({ ledgerId: l.ledger_id, class: flag.class, defectId: l.defect_id, defectName: flag.defectName, entity, ref: l.record_ref, explanation: flag.explanation });
        continue;
      }
      const row = rows[idx]!;
      if (l.field) { row.flags[l.field] ??= flag; if (!cols.includes(l.field)) cols.push(l.field); }
      else row.rowFlags.push(flag);
      if (!flaggedKeys.has(entity)) flaggedKeys.set(entity, new Set());
      flaggedKeys.get(entity)!.add(String(idx));
    }
    const touched = flaggedKeys.get(entity) ?? new Set<string>();
    const picked = rows.filter((_, i) => (opts.onlyFlagged ? touched.has(String(i)) : opts.onlyClean ? !touched.has(String(i)) : true));
    tables.push({ entity, columns: cols, rows: picked, totalRows: rows.length });
  }
  return { tables, findings, flaggedKeys };
}

const PCT = (v: unknown): number => (typeof v === 'number' ? v : typeof v === 'string' && /^\d+(\.\d+)?$/.test(v) ? Number(v) : 0);

async function defaultScenario(mode: ModeId, size: 'small' | 'big' = 'small'): Promise<Scenario> {
  if (size === 'big') throw new ApiError('validation', 'The large samples need the backend; demo mode only has the small ones.', 'needs-backend');
  const { pack } = PACKS[mode];
  type Cfg = {
    seed: number | string; profile: string;
    quality_mix?: { dataset?: Record<string, number>; entities?: Record<string, Record<string, number>> };
    defects?: { id: string; defect_id: string; count?: number; percentage?: number; target?: { entity?: string; field?: string } }[];
    boundary_cases?: { id: string; target: { entity: string; field?: string } }[];
    outputs?: { formats?: string[] }; date_range?: { start: string; end: string };
    distributions?: Record<string, Record<string, unknown>>;
  };
  const cfg = await json<Cfg>(`packs/${pack}/generation_config.json`);
  const profile = (await profilesOf()).find((p) => p.profile_id === cfg.profile);
  const manifest = await manifestOf(mode);
  const main = PACKS[mode].mainEntity;
  const ds = cfg.quality_mix?.dataset ?? {};
  const pick = (k: string, fallback: unknown) => (ds[k] !== undefined ? PCT(ds[k]) : PCT(fallback));
  const entityMix: Scenario['entityMix'] = {};
  for (const [e, m] of Object.entries(cfg.quality_mix?.entities ?? {})) {
    entityMix[e] = {};
    if (m.bad_pct !== undefined) entityMix[e].badPct = PCT(m.bad_pct);
    if (m.anomaly_pct !== undefined) entityMix[e].anomalyPct = PCT(m.anomaly_pct);
    if (m.boundary_valid_pct !== undefined) entityMix[e].boundaryPct = PCT(m.boundary_valid_pct);
  }
  return {
    profileId: cfg.profile, seed: String(cfg.seed),
    volume: { ...(manifest.record_counts ?? {}) },
    badPct: pick('bad_pct', profile?.quality_mix?.bad_pct), anomalyPct: pick('anomaly_pct', profile?.quality_mix?.anomaly_pct), boundaryPct: pick('boundary_valid_pct', profile?.quality_mix?.boundary_valid_pct),
    entityMix,
    defects: [
      ...(cfg.defects ?? []).map((d) => ({ id: d.id, defectId: d.defect_id, entity: d.target?.entity ?? main, field: d.target?.field, ...(d.count !== undefined ? { count: d.count } : {}), ...(d.percentage !== undefined ? { pct: d.percentage } : {}) })),
      ...(cfg.boundary_cases ?? []).map((b) => ({ id: b.id, defectId: 'BOUNDARY_VALUE', entity: b.target.entity, field: b.target.field })),
    ],
    distributions: Object.entries(cfg.distributions ?? {}).map(([key, d]) => ({ key, ...d }) as DistributionRule),
    formats: cfg.outputs?.formats ?? ['csv', 'json'],
    dateFrom: cfg.date_range?.start ?? '2026-06-01', dateTo: cfg.date_range?.end ?? '2026-11-20',
  };
}

/** Which ledger rows the user's scenario keeps: selected rule ids and non-zero class percentages. */
export function applyScenario(ledger: LedgerRow[], s: Scenario): LedgerRow[] {
  const ids = new Set(s.defects.map((d) => d.id));
  return ledger.filter((l) => {
    if (!ids.has(l.config_rule_id)) return false;
    const cls = l.case_class === 'anomaly' ? 'anomaly' : l.case_class === 'boundary_valid' ? 'boundary_valid' : 'bad';
    const rule = s.defects.find((d) => d.id === l.config_rule_id);
    const explicit = rule?.count !== undefined || rule?.pct !== undefined;
    return explicit || pctFor(s, l.entity, cls).pct > 0;
  });
}

const STAGES: { id: string; label: string; to: number }[] = [
  { id: 'import', label: 'Import schema', to: 0.1 }, { id: 'generate', label: 'Generate valid rows', to: 0.45 },
  { id: 'inject', label: 'Inject defects', to: 0.7 }, { id: 'write', label: 'Write files and manifest', to: 0.9 }, { id: 'validate', label: 'Validate output', to: 1 },
];
export const SIMULATED_RUN_MS = 6000;
const cancelled = new Set<string>();

export const fixtureApi: SynthForgeApi = {
  source: 'fixture',
  listModes: async () => MODES,
  getSampleSchema: (mode) => schemaOf(mode),
  getDefaultScenario: defaultScenario,
  getCatalog: catalogOf,
  getProfiles: profilesOf,

  async importSchema(req: ImportRequest): Promise<ImportResult> {
    const rejection = privacyGate(req.text, req.format);
    if (rejection) return { ok: false, rejection };
    const needsBackend: Partial<Record<ImportFormat, string>> = { sql_ddl: 'SQL DDL', json_schema: 'JSON Schema', openapi: 'OpenAPI', csv_dictionary: 'CSV data dictionary' };
    const looksCanonical = req.format === 'canonical_json' || (req.format === 'auto' && req.text.trimStart().startsWith('{'));
    if (!looksCanonical) {
      const label = needsBackend[req.format] ?? 'This format';
      return { ok: false, rejection: { code: 'parser-unavailable', rule: 'fixture-mode', message: `${label} files pass the privacy check, but reading them needs the backend importers. Fixture mode cannot parse them; load a bundled sample schema instead.` } };
    }
    const parsed = CanonicalSchemaZ.safeParse(JSON.parse(req.text));
    if (!parsed.success) {
      const i = parsed.error.issues[0]!;
      return { ok: false, rejection: { code: 'not-a-schema', rule: 'canonical-shape', location: i.path.join('.') || undefined, message: `Not a valid canonical schema: ${i.message}${i.path.length ? ` at ${i.path.join('.')}` : ''}.` } };
    }
    return { ok: true, schema: parsed.data, warnings: [] };
  },

  async getCleanPreview(req): Promise<CleanPreview> {
    const def = PACKS[req.mode];
    const ledger = req.mode === 'etl' ? [] : await readLedger(req.mode);
    const built = await build(req.mode, def.cleanPack, ledger, { onlyFlagged: false, onlyClean: true });
    return {
      source: 'fixture', tables: built.tables,
      notes: [req.mode === 'etl' ? 'Rows come from organizer pack P01 (all valid).' : `Rows are the records of organizer pack ${def.pack.slice(0, 3)} that carry no deliberate defect.`, 'Fixture mode: the seed, volume and schema edits you make do not change these rows.'],
    };
  },

  async getDefectPreview(req): Promise<DefectPreview> {
    const ledger = applyScenario(await readLedger(req.mode), req.scenario);
    const built = await build(req.mode, PACKS[req.mode].pack, ledger, { onlyFlagged: true, onlyClean: false });
    const counts = { bad: 0, anomaly: 0, boundary_valid: 0 };
    for (const l of ledger) counts[l.case_class === 'anomaly' ? 'anomaly' : l.case_class === 'boundary_valid' ? 'boundary_valid' : 'bad']++;
    return {
      source: 'fixture', tables: built.tables.filter((t) => t.rows.length), findings: built.findings, counts,
      notes: ['Fixture mode: defects shown are the organizer pack\'s planted defects, filtered by the rules and percentages you selected. Custom rules cannot be previewed until the live backend is connected.'],
    };
  },

  async startRun(req: PreviewRequest): Promise<RunHandle> {
    const startedAt = Date.now();
    return { runId: `fx-${req.mode}-${startedAt}`, startedAt };
  },

  async getRunStatus(h: RunHandle): Promise<RunStatus> {
    const mode = h.runId.split('-')[1] as ModeId;
    const total = (await reportOf(mode)).summary.total_records;
    const elapsed = Date.now() - h.startedAt;
    const isCancelled = cancelled.has(h.runId);
    const progress = Math.min(1, elapsed / SIMULATED_RUN_MS);
    const done = !isCancelled && progress >= 1;
    const stages: RunStage[] = STAGES.map((s, i) => {
      const from = i === 0 ? 0 : STAGES[i - 1]!.to;
      return { id: s.id, label: s.label, state: progress >= s.to ? 'done' : progress >= from && !isCancelled ? 'active' : 'pending' };
    });
    return {
      runId: h.runId, state: isCancelled ? 'cancelled' : done ? 'succeeded' : 'running', progress, stages,
      rowsDone: Math.round(total * progress), rowsTotal: total, elapsedMs: elapsed, simulated: true,
      message: 'Simulated progress: fixture mode does not generate data.',
    };
  },

  async cancelRun(h) { cancelled.add(h.runId); },

  async listConfigs() { return Object.values(readStore()).filter((v) => v.length).map(summaryOf).sort((a, b) => b.updated_at.localeCompare(a.updated_at)); },
  async saveConfig(req) { return storeSave(req); },
  async getConfig(id, version) { return storeGet(id, version); },
  async listConfigVersions(id) { storeGet(id); return readStore()[id]!.map((v) => ({ version: v.version, created_at: v.created_at, note: v.note, hash: v.hash })); },
  async cloneConfig(id, name, version) {
    const src = storeGet(id, version);
    return storeSave({ name: name || `${src.name} (copy)`, mode: src.mode, schema: src.schema, scenario: src.scenario }, origin(src), `cloned from ${src.name} v${src.version}`);
  },
  async deleteConfig(id) { storeGet(id); const s = readStore(); delete s[id]; writeStore(s); },
  async importConfig(text): Promise<ConfigImportResult> {
    const rejection = privacyGate(text, 'canonical_json');
    if (rejection && rejection.code !== 'looks-like-data') return { ok: false, rejection };
    let data: Partial<SavedConfig> & { format?: string };
    try { data = JSON.parse(text); } catch (e) { return { ok: false, rejection: { code: 'invalid-json', rule: 'parse', message: `Not valid JSON: ${(e as Error).message}` } }; }
    if (data.format !== 'synthforge-config' || !data.schema || !data.scenario || !data.mode) throw new ApiError('validation', 'This is not a SynthForge configuration file.', 'bad-config-file');
    const saved = storeSave({ name: data.name ?? 'Imported configuration', mode: data.mode, schema: data.schema, scenario: data.scenario }, { id: data.id ?? '', version: data.version ?? 1, name: data.name ?? '' }, `imported from a file (${data.name} v${data.version})`);
    const summary = summaryOf(readStore()[saved.id]!);
    return { ok: true, ...summary };
  },
  async rerun(): Promise<never> { throw new ApiError('server', 'Rerunning needs the backend; the demo mode only replays the organisers sample packs.', 'fixture-mode'); },
  async compareRuns(): Promise<never> { throw new ApiError('server', 'Comparing runs needs the backend.', 'fixture-mode'); },
  async testDatabase(): Promise<never> { throw new ApiError('server', 'Loading into a database needs the backend; the demo mode has no real run to load.', 'fixture-mode'); },
  async testDelivery(): Promise<never> { throw new ApiError('server', 'Delivering a run needs the backend; the demo mode has no real run.', 'fixture-mode'); },
  async startDelivery(): Promise<never> { throw new ApiError('server', 'Delivering a run needs the backend; the demo mode has no real run.', 'fixture-mode'); },
  async getDelivery(): Promise<never> { throw new ApiError('server', 'Delivering a run needs the backend; the demo mode has no real run.', 'fixture-mode'); },
  async cancelDelivery(): Promise<never> { throw new ApiError('server', 'Delivering a run needs the backend; the demo mode has no real run.', 'fixture-mode'); },
  async loadRun(): Promise<never> { throw new ApiError('server', 'Loading into a database needs the backend; the demo mode has no real run to load.', 'fixture-mode'); },
  async getQualityReport(_h, mode) { return reportOf(mode); },

  async getResults(h, mode): Promise<RunResults> {
    const [report, manifest, ledger] = await Promise.all([reportOf(mode), manifestOf(mode), readLedger(mode)]);
    const built = await build(mode, PACKS[mode].pack, ledger, { onlyFlagged: false, onlyClean: false });
    const files: ResultFile[] = [
      { fileId: 'ledger', name: 'anomaly_ledger.csv', kind: 'ledger', format: 'csv', records: ledger.length, downloadable: true },
      { fileId: 'manifest', name: 'manifest.json', kind: 'manifest', format: 'json', downloadable: true },
      { fileId: 'report', name: 'quality_report.json', kind: 'report', format: 'json', downloadable: true },
      { fileId: 'config', name: 'generation_config.json', kind: 'config', format: 'json', downloadable: true },
      ...PACKS[mode].entities.map((e): ResultFile => ({ fileId: `data:${e}`, name: mode === 'pipeline' ? 'shipment_events.jsonl' : mode === 'api' ? 'requests.jsonl' : `${e}.json`, kind: 'data', format: mode === 'pipeline' || mode === 'api' ? 'jsonl' : 'json', entity: e, records: built.tables.find((t) => t.entity === e)?.totalRows, downloadable: true })),
    ];
    return { source: 'fixture', runId: h.runId, summary: report.summary, manifest, files, tables: built.tables, ledger, inventory: manifest.outputs };
  },

  async getFile(_h, mode, fileId) {
    const { pack } = PACKS[mode];
    if (fileId === 'ledger') return { filename: 'anomaly_ledger.csv', mime: 'text/csv', content: await raw(`packs/${pack}/anomaly_ledger.csv`) };
    if (fileId === 'manifest') return { filename: 'manifest.json', mime: 'application/json', content: await raw(`packs/${pack}/manifest.json`) };
    if (fileId === 'report') return { filename: 'quality_report.json', mime: 'application/json', content: await raw(`packs/${pack}/quality_report.json`) };
    if (fileId === 'config') return { filename: 'generation_config.json', mime: 'application/json', content: await raw(`packs/${pack}/generation_config.json`) };
    if (fileId.startsWith('data:')) {
      const entity = fileId.slice(5);
      if (mode === 'etl') return { filename: `${entity}.json`, mime: 'application/json', content: await raw(`packs/${pack}/data/${entity}.json`) };
      if (mode === 'pipeline') {
        const parts = await Promise.all(HOURS.map((h) => raw(`packs/${pack}/data/hour=${h}.jsonl`)));
        return { filename: 'shipment_events.jsonl', mime: 'application/x-ndjson', content: parts.join('') };
      }
      if (mode === 'api') return { filename: 'requests.jsonl', mime: 'application/x-ndjson', content: await raw(`packs/${pack}/data/requests.jsonl`) };
      return { filename: 'registrations.json', mime: 'application/json', content: await raw(`packs/${pack}/data/registrations.json`) };
    }
    throw new ApiError('not-found', `Unknown file: ${fileId}`);
  },
};

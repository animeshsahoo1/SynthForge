import type { CanonicalSchema, Catalog, LedgerRow, Manifest, Profile, QualityReport } from '../types';

/**
 * The ONLY surface the UI uses to get data. Two implementations exist:
 *  - fixtureApi.ts: temporary data derived from the organizer sample ZIP (source: 'fixture')
 *  - liveApi.ts:    HTTP calls to the FastAPI backend (source: 'live')
 * Nothing under src/features or src/components imports a fixture directly.
 */
export type DataSource = 'fixture' | 'live';
export type ModeId = 'etl' | 'pipeline' | 'api' | 'form';

export interface ModeInfo {
  id: ModeId;
  title: string;
  tagline: string;
  description: string;
  /** What the tester gets, in one line each. */
  outputs: string[];
  /** Mode-specific vocabulary for UI copy. */
  recordNoun: string;
}

export interface DefectRule {
  id: string;
  defectId: string;
  entity: string;
  field?: string;
  /** explicit row count (wins over percentages) */
  count?: number;
  /** explicit percentage of the entity's rows */
  pct?: number;
  /** pipeline batch-level defects: which batch (0 = the first); absent lets the engine pick a free one */
  batch?: number;
}

export type DistributionType = 'uniform' | 'normal' | 'weighted' | 'sequential' | 'skewed' | 'optional_parent';
/** How one field's values are spread. ``key`` is ``entity.field`` (or a bare field in a one-entity schema, or ``tags.count`` for an array length). */
export interface DistributionRule {
  key: string;
  type: DistributionType;
  weights?: Record<string, number>;
  mean?: number; stddev?: number;
  min?: number | string; max?: number | string;
  start?: number | string; end?: string; step?: number; step_minutes?: number;
  decay?: number;
  relationship?: string; null_rate?: number;
  [extra: string]: unknown;
}

export type WebFormSetting = 'auto' | 'off' | 'within_budget' | 'all';

export interface MixOverride { badPct?: number; anomalyPct?: number; boundaryPct?: number }

export interface Scenario {
  profileId: string;
  seed: string;
  /** rows (events/cases) per entity */
  volume: Record<string, number>;
  badPct: number;
  anomalyPct: number;
  boundaryPct: number;
  /** entity-level overrides of the dataset percentages (precedence: rule > entity > dataset > profile) */
  entityMix?: Record<string, MixOverride>;
  defects: DefectRule[];
  /** per-field value distributions; absent in drafts saved before this existed */
  distributions?: DistributionRule[];
  /** web form tests: absent or "auto" leaves it to the profile; see docs/modules/defects.md */
  boundaryPairs?: WebFormSetting;
  badInputs?: WebFormSetting;
  formats: string[];
  dateFrom: string;
  dateTo: string;
}

export interface CellFlag {
  ledgerId: string;
  class: 'bad' | 'anomaly' | 'boundary_valid';
  defectId: string;
  defectName: string;
  field: string;
  original: string;
  injected: string;
  expectedCheck: string;
  explanation: string;
}

export interface PreviewRow {
  /** stable identity (primary key text) */
  key: string;
  /** 1-based position in the entity's records */
  position: number;
  cells: Record<string, string | undefined>;
  /** field name -> flag */
  flags: Record<string, CellFlag>;
  /** flags that concern the whole row (duplicate key, duplicate record...) */
  rowFlags: CellFlag[];
}

export interface PreviewTable {
  entity: string;
  columns: string[];
  rows: PreviewRow[];
  totalRows: number;
}

export interface Finding {
  ledgerId: string;
  class: 'bad' | 'anomaly' | 'boundary_valid';
  defectId: string;
  defectName: string;
  entity: string;
  ref: string;
  explanation: string;
}

export interface CleanPreview {
  source: DataSource;
  tables: PreviewTable[];
  notes: string[];
}

export interface DefectPreview {
  source: DataSource;
  tables: PreviewTable[];
  /** batch/entity-level findings that have no row to highlight (missing batch, removed parent, volume spike) */
  findings: Finding[];
  counts: { bad: number; anomaly: number; boundary_valid: number };
  notes: string[];
  /** live backend only: rows requested by the quality mix, planned by the engine and actually injected, per entity and class */
  budget?: PreviewBudgetLine[];
}

export interface PreviewBudgetLine {
  entity: string;
  class: 'bad' | 'anomaly' | 'boundary_valid';
  requested: number;
  planned: number;
  injected: number;
  /** why requested rows were not planned; empty when they were */
  reason: string;
}

export type RunState = 'running' | 'succeeded' | 'failed' | 'cancelled';
export interface RunStage { id: string; label: string; state: 'pending' | 'active' | 'done' | 'failed' }
export interface RunHandle { runId: string; startedAt: number }
export interface RunStatus {
  runId: string;
  state: RunState;
  progress: number; // 0..1
  stages: RunStage[];
  rowsDone: number;
  rowsTotal: number;
  elapsedMs: number;
  message?: string;
  /** true when the progress is a simulation (fixture mode). */
  simulated: boolean;
}

export interface ResultFile {
  fileId: string;
  name: string;
  kind: 'data' | 'ledger' | 'manifest' | 'report' | 'config';
  format: string;
  entity?: string;
  records?: number;
  bytes?: number;
  sha256?: string;
  downloadable: boolean;
}

export interface RunResults {
  source: DataSource;
  runId: string;
  summary: QualityReport['summary'];
  manifest: Manifest;
  files: ResultFile[];
  /** the written data, with highlighted cells, for the data viewer */
  tables: PreviewTable[];
  ledger: LedgerRow[];
  /** every file in the organizer manifest (inventory), whether or not it can be downloaded here */
  inventory: Manifest['outputs'];
  /** absent in fixture mode; set by the backend when a ZIP exists */
  zipUrl?: string;
}

export interface FileContent { filename: string; mime: string; content: string }

/** What the user says the file is. The server reads the content itself, so 'auto' and a wrong choice both still import. */
export type ImportFormat = 'auto' | 'canonical_json' | 'sql_ddl' | 'json_schema' | 'openapi' | 'csv_dictionary';
export interface ImportRequest { name: string; text: string; format: ImportFormat }
export interface Rejection { code: string; message: string; location?: string; rule: string }
export type ImportResult = { ok: true; schema: CanonicalSchema; warnings: string[] } | { ok: false; rejection: Rejection };

export interface PreviewRequest { mode: ModeId; schema: CanonicalSchema; scenario: Scenario }

/** A saved configuration (requirement 16): the mode, the schema and the scenario, with its history. */
export interface ConfigOrigin { id: string; version: number; name: string }
export interface ConfigSummary {
  id: string; name: string; mode: ModeId; version: number; versions: number; updated_at: string; note: string;
  parent: ConfigOrigin | null; entities: string[];
}
export interface SavedConfig {
  id: string; name: string; mode: ModeId; version: number; created_at: string; note: string; parent: ConfigOrigin | null; hash: string;
  schema: CanonicalSchema; scenario: Scenario;
}
export interface ConfigVersionInfo { version: number; created_at: string; note: string; hash: string }
export interface SaveConfigRequest { id?: string; name: string; mode: ModeId; schema: CanonicalSchema; scenario: Scenario; note?: string }
export interface SaveConfigResult { id: string; name: string; version: number; unchanged: boolean }
export type ConfigImportResult = ({ ok: true } & ConfigSummary) | { ok: false; rejection: Rejection };

/** A second run of the same request, and how its files compare with the first run's. */
export interface RerunResult { runId: string; startedAt: number; rerunOf: string; varied: boolean }
export interface RunComparison {
  a: string; b: string; seedA: string; seedB: string; identical: boolean; same: number; different: number;
  files: { path: string; a: string | null; b: string | null; same: boolean }[];
}

/** Where step 9 loads the tables. The password is sent for one request and never stored. */
export type DbTarget =
  | { kind: 'postgres'; url?: string; host?: string; port?: number; database?: string; user?: string; password?: string; sslmode?: string }
  | { kind: 'sqlite'; path: string };
export interface DbTestResult { ok: boolean; server: string; database: string; user?: string; canCreateSchema?: boolean; message?: string | null }
export interface DbLoadTable { entity: string; rows: number; loaded: number; refused: number; reasons: string[] }
export interface DbLoadResult {
  kind: 'postgres' | 'sqlite'; runId: string; database: string; schema: string | null; tables: DbLoadTable[];
  refused: number; notes: string[]; query: string | null; elapsedMs: number;
}

/** Step 9 for pipeline and API runs: where the run is delivered. Secrets are sent for one request and never stored. */
export type DeliveryTarget =
  | { kind: 'folder'; path: string }
  | { kind: 's3'; bucket: string; prefix?: string; endpoint?: string; region?: string; accessKey?: string; secretKey?: string }
  | { kind: 'kafka'; bootstrap: string; topic: string; checkpointsTopic?: string; delayMs?: number; security?: string; mechanism?: string; username?: string; password?: string }
  | { kind: 'http'; baseUrl: string; headers?: { name: string; value: string }[]; timeoutMs?: number; includeBatch?: boolean; verifyTls?: boolean };
export type ReplayVerdict = 'pass' | 'accepted-bad' | 'rejected-good' | 'server-error' | 'other-status' | 'no-answer';
export interface ReplayCase {
  caseId: string; class: string; method: string; path: string; expected: number; actual: number | null; verdict: ReplayVerdict;
  ms: number; expectedErrors: string; rules: string; response: string; error: string | null;
}
export type DeliveryResult =
  | { kind: 'folder' | 's3'; location: string; files: number; bytes: number }
  | { kind: 'kafka'; location: string; topic: string; checkpointsTopic: string | null; messages: number; batches: { ingestDate: string; hour: number; events: number }[]; gaps: string[] }
  | { kind: 'http'; location: string; cases: ReplayCase[]; counts: Partial<Record<ReplayVerdict, number>>; passed: number; total: number };
export interface DeliveryStatus {
  deliveryId: string; kind: DeliveryTarget['kind']; runId: string; state: 'running' | 'succeeded' | 'failed' | 'cancelled';
  done: number; total: number; message: string | null; elapsedMs: number; result: DeliveryResult | null;
}

export interface SynthForgeApi {
  readonly source: DataSource;
  listModes(): Promise<ModeInfo[]>;
  getSampleSchema(mode: ModeId): Promise<CanonicalSchema>;
  /** The mode's sample scenario; ``big`` is the large-volume variant (live server only). */
  getDefaultScenario(mode: ModeId, size?: 'small' | 'big'): Promise<Scenario>;
  getCatalog(): Promise<Catalog>;
  getProfiles(): Promise<Profile[]>;
  importSchema(req: ImportRequest): Promise<ImportResult>;
  getCleanPreview(req: PreviewRequest): Promise<CleanPreview>;
  getDefectPreview(req: PreviewRequest): Promise<DefectPreview>;
  startRun(req: PreviewRequest): Promise<RunHandle>;
  getRunStatus(handle: RunHandle): Promise<RunStatus>;
  cancelRun(handle: RunHandle): Promise<void>;
  getResults(handle: RunHandle, mode: ModeId, scenario: Scenario): Promise<RunResults>;
  getQualityReport(handle: RunHandle, mode: ModeId): Promise<QualityReport>;
  getFile(handle: RunHandle, mode: ModeId, fileId: string): Promise<FileContent>;
  listConfigs(): Promise<ConfigSummary[]>;
  saveConfig(req: SaveConfigRequest): Promise<SaveConfigResult>;
  getConfig(id: string, version?: number): Promise<SavedConfig>;
  listConfigVersions(id: string): Promise<ConfigVersionInfo[]>;
  cloneConfig(id: string, name?: string, version?: number): Promise<SaveConfigResult>;
  deleteConfig(id: string): Promise<void>;
  importConfig(text: string): Promise<ConfigImportResult>;
  rerun(handle: RunHandle, seed?: string): Promise<RerunResult>;
  compareRuns(a: string, b: string): Promise<RunComparison>;
  testDatabase(target: DbTarget): Promise<DbTestResult>;
  loadRun(handle: RunHandle, target: DbTarget): Promise<DbLoadResult>;
  testDelivery(target: DeliveryTarget): Promise<{ ok: boolean; message: string }>;
  startDelivery(handle: RunHandle, target: DeliveryTarget): Promise<{ deliveryId: string }>;
  getDelivery(id: string): Promise<DeliveryStatus>;
  cancelDelivery(id: string): Promise<void>;
}

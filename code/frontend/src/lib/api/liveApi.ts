/**
 * Live implementation: the only file that knows the backend's URLs and wire format.
 * Endpoints are PROPOSED (see ../../../API_INTEGRATION.md). When the backend differs, change the `routes` table and
 * the `adapt*` functions below; no screen needs to change.
 */
import { z } from 'zod';
import { ApiError } from './errors';
import { apiConfig } from './config';
import { CanonicalSchemaZ, CatalogZ, ProfileZ, QualityReportZ } from '../types';
import { MODES } from './fixtureApi';
import type { CleanPreview, ConfigImportResult, ConfigSummary, ConfigVersionInfo, DefectPreview, FileContent, ImportResult, DbLoadResult, DbTestResult, DeliveryStatus, RerunResult, RunComparison, RunHandle, RunResults, RunStatus, SaveConfigResult, SavedConfig, SynthForgeApi } from './contract';

/** One place for every endpoint path. */
export const routes = {
  sampleSchema: (mode: string) => `/samples/${mode}/schema`,
  sampleScenario: (mode: string, size = 'small') => `/samples/${mode}/scenario${size === 'big' ? '?size=big' : ''}`,
  catalog: () => '/catalog',
  importSchema: () => '/schemas/import',
  previewClean: () => '/preview/clean',
  previewDefects: () => '/preview/defects',
  runs: () => '/runs',
  run: (id: string) => `/runs/${encodeURIComponent(id)}`,
  runStatus: (id: string) => `/runs/${encodeURIComponent(id)}/status`,
  runCancel: (id: string) => `/runs/${encodeURIComponent(id)}/cancel`,
  runReport: (id: string) => `/runs/${encodeURIComponent(id)}/report`,
  configs: () => '/configs',
  config: (id: string) => `/configs/${encodeURIComponent(id)}`,
  configVersions: (id: string) => `/configs/${encodeURIComponent(id)}/versions`,
  configClone: (id: string) => `/configs/${encodeURIComponent(id)}/clone`,
  configImport: () => '/configs/import',
  rerun: (id: string) => `/runs/${encodeURIComponent(id)}/rerun`,
  compare: (a: string, b: string) => `/runs/${encodeURIComponent(a)}/compare/${encodeURIComponent(b)}`,
  dbTest: () => '/db/test',
  load: (id: string) => `/runs/${encodeURIComponent(id)}/load`,
  deliverTest: () => '/deliver/test',
  deliver: (id: string) => `/runs/${encodeURIComponent(id)}/deliver`,
  delivery: (id: string) => `/deliveries/${encodeURIComponent(id)}`,
  deliveryCancel: (id: string) => `/deliveries/${encodeURIComponent(id)}/cancel`,
  runFile: (id: string, file: string) => `/runs/${encodeURIComponent(id)}/files/${encodeURIComponent(file)}`,
} as const;

interface ErrorEnvelope { error?: { code?: string; message?: string; details?: unknown } }

async function request(method: 'GET' | 'POST' | 'DELETE', path: string, body?: unknown): Promise<Response> {
  const ctl = new AbortController();
  const timer = setTimeout(() => ctl.abort(), apiConfig.timeoutMs);
  let res: Response;
  try {
    res = await fetch(`${apiConfig.baseUrl}${path}`, {
      method, signal: ctl.signal, headers: body !== undefined ? { 'Content-Type': 'application/json', Accept: 'application/json' } : { Accept: 'application/json' },
      body: body !== undefined ? JSON.stringify(body) : undefined,
    });
  } catch (e) {
    throw new ApiError('network', (e as Error)?.name === 'AbortError' ? `The server did not answer within ${Math.round(apiConfig.timeoutMs / 1000)} s.` : 'Cannot reach the SynthForge server. Check that the backend is running.', 'network');
  } finally { clearTimeout(timer); }
  if (!res.ok) {
    let env: ErrorEnvelope = {};
    try { env = (await res.json()) as ErrorEnvelope; } catch { /* not JSON */ }
    const kind = res.status === 422 || res.status === 400 ? 'validation' : res.status === 404 ? 'not-found' : 'server';
    throw new ApiError(kind, env.error?.message ?? `Request failed (${res.status} ${res.statusText}).`, env.error?.code ?? String(res.status), env.error?.details);
  }
  return res;
}

async function json<T>(method: 'GET' | 'POST', path: string, body?: unknown, schema?: z.ZodType<T>): Promise<T> {
  const res = await request(method, path, body);
  let data: unknown;
  try { data = res.status === 204 ? {} : await res.json(); } catch { throw new ApiError('server', 'The server returned something that is not JSON.', 'bad-response'); }
  if (!schema) return data as T;
  const parsed = schema.safeParse(data);
  if (!parsed.success) throw new ApiError('server', `Unexpected response from ${path}: ${parsed.error.issues[0]?.path.join('.') || 'body'} ${parsed.error.issues[0]?.message ?? ''}`.trim(), 'bad-response', parsed.error.issues);
  return parsed.data;
}

const StatusZ = z.looseObject({
  runId: z.string(), state: z.enum(['running', 'succeeded', 'failed', 'cancelled']), progress: z.number(),
  stages: z.array(z.looseObject({ id: z.string(), label: z.string(), state: z.enum(['pending', 'active', 'done', 'failed']) })),
  rowsDone: z.number(), rowsTotal: z.number(), elapsedMs: z.number(),
});
const HandleZ = z.looseObject({ runId: z.string(), startedAt: z.number().optional() });

/** Everything the backend returns is stamped 'live' so the UI never labels it as a fixture. */
const live = <T extends object>(v: T): T & { source: 'live' } => ({ ...v, source: 'live' });

export const liveApi: SynthForgeApi = {
  source: 'live',
  listModes: async () => MODES,
  getSampleSchema: (mode) => json('GET', routes.sampleSchema(mode), undefined, CanonicalSchemaZ),
  getDefaultScenario: (mode, size) => json('GET', routes.sampleScenario(mode, size)),
  getCatalog: () => json('GET', routes.catalog(), undefined, CatalogZ),
  getProfiles: async () => (await json('GET', routes.catalog(), undefined, z.looseObject({ profiles: z.array(ProfileZ) }))).profiles,
  importSchema: async (req) => {
    const r = await json<ImportResult>('POST', routes.importSchema(), req);
    return r.ok ? { ...r, schema: CanonicalSchemaZ.parse(r.schema), warnings: r.warnings ?? [] } : r;
  },
  getCleanPreview: async (req) => live(await json<CleanPreview>('POST', routes.previewClean(), req)),
  getDefectPreview: async (req) => live(await json<DefectPreview>('POST', routes.previewDefects(), req)),
  startRun: async (req): Promise<RunHandle> => {
    const h = await json('POST', routes.runs(), req, HandleZ);
    return { runId: h.runId, startedAt: h.startedAt ?? Date.now() };
  },
  getRunStatus: async (h): Promise<RunStatus> => ({ simulated: false, ...(await json('GET', routes.runStatus(h.runId), undefined, StatusZ)) }) as RunStatus,
  cancelRun: async (h) => { await request('POST', routes.runCancel(h.runId), {}); },
  getResults: async (h) => live(await json<RunResults>('GET', routes.run(h.runId))),
  getQualityReport: (h) => json('GET', routes.runReport(h.runId), undefined, QualityReportZ),
  listConfigs: async () => (await json<{ configs: ConfigSummary[] }>('GET', routes.configs())).configs,
  saveConfig: (req) => json<SaveConfigResult>('POST', routes.configs(), req),
  getConfig: (id, version) => json<SavedConfig>('GET', `${routes.config(id)}${version ? `?version=${version}` : ''}`),
  listConfigVersions: async (id) => (await json<{ versions: ConfigVersionInfo[] }>('GET', routes.configVersions(id))).versions,
  cloneConfig: (id, name, version) => json<SaveConfigResult>('POST', routes.configClone(id), { name, version }),
  deleteConfig: async (id) => { await request('DELETE', routes.config(id)); },
  importConfig: (text) => json<ConfigImportResult>('POST', routes.configImport(), { text }),
  rerun: (h, seed) => json<RerunResult>('POST', routes.rerun(h.runId), seed ? { seed } : {}),
  compareRuns: (a, b) => json<RunComparison>('GET', routes.compare(a, b)),
  testDatabase: (target) => json<DbTestResult>('POST', routes.dbTest(), { target }),
  loadRun: (h, target) => json<DbLoadResult>('POST', routes.load(h.runId), { target }),
  testDelivery: (target) => json<{ ok: boolean; message: string }>('POST', routes.deliverTest(), { target }),
  startDelivery: (h, target) => json<{ deliveryId: string }>('POST', routes.deliver(h.runId), { target }),
  getDelivery: (id) => json<DeliveryStatus>('GET', routes.delivery(id)),
  cancelDelivery: async (id) => { await json('POST', routes.deliveryCancel(id), {}); },
  getFile: async (h, _mode, fileId): Promise<FileContent> => {
    const res = await request('GET', routes.runFile(h.runId, fileId));
    const type = res.headers.get('content-type') ?? '';
    if (type.includes('application/json')) {
      const body = (await res.json()) as Partial<FileContent>;
      if (typeof body.content === 'string' && body.filename) return { filename: body.filename, mime: body.mime ?? 'text/plain', content: body.content };
      return { filename: `${fileId}.json`, mime: 'application/json', content: JSON.stringify(body, null, 2) };
    }
    const cd = res.headers.get('content-disposition') ?? '';
    const name = /filename\*?=(?:UTF-8'')?"?([^";]+)"?/i.exec(cd)?.[1];
    return { filename: name ? decodeURIComponent(name) : fileId, mime: type.split(';')[0] || 'text/plain', content: await res.text() };
  },
};

/**
 * Live implementation: thin fetch client for the PROPOSED backend contract (see ../../../API_INTEGRATION.md).
 * The contract is not confirmed by the backend owners yet, so endpoints and shapes here are provisional.
 * Only the calls the UI needs are implemented; anything the backend does not provide yet throws a clear ApiError.
 */
import { ApiError } from './errors';
import { CanonicalSchemaZ, CatalogZ, ProfileZ, QualityReportZ } from '../types';
import { MODES } from './fixtureApi';
import type { SynthForgeApi } from './contract';

async function http<T>(method: 'GET' | 'POST', path: string, body?: unknown): Promise<T> {
  let res: Response;
  try {
    res = await fetch(`/api${path}`, { method, headers: body ? { 'Content-Type': 'application/json' } : undefined, body: body ? JSON.stringify(body) : undefined });
  } catch {
    throw new ApiError('network', 'Cannot reach the SynthForge server. Check that the backend is running.');
  }
  if (!res.ok) {
    let env: { error?: { code?: string; message?: string; details?: unknown } } = {};
    try { env = await res.json(); } catch { /* not JSON */ }
    throw new ApiError(res.status === 422 ? 'validation' : res.status === 404 ? 'not-found' : 'server', env.error?.message ?? `Request failed (${res.status})`, env.error?.code, env.error?.details);
  }
  return (await res.json()) as T;
}

export const liveApi: SynthForgeApi = {
  source: 'live',
  listModes: async () => MODES,
  getSampleSchema: async (mode) => CanonicalSchemaZ.parse(await http('GET', `/samples/${mode}/schema`)),
  getDefaultScenario: (mode) => http('GET', `/samples/${mode}/scenario`),
  getCatalog: async () => CatalogZ.parse(await http('GET', '/catalog')),
  getProfiles: async () => ProfileZ.array().parse((await http<{ profiles: unknown[] }>('GET', '/catalog')).profiles),
  importSchema: (req) => http('POST', '/schemas/import', req),
  getCleanPreview: (req) => http('POST', '/preview/clean', req),
  getDefectPreview: (req) => http('POST', '/preview/defects', req),
  startRun: (req) => http('POST', '/runs', req),
  getRunStatus: (h) => http('GET', `/runs/${h.runId}/status`),
  cancelRun: async (h) => { await http('POST', `/runs/${h.runId}/cancel`, {}); },
  getResults: (h) => http('GET', `/runs/${h.runId}`),
  getQualityReport: async (h) => QualityReportZ.parse(await http('GET', `/runs/${h.runId}/report`)),
  getFile: (h, _m, fileId) => http('GET', `/runs/${h.runId}/files/${encodeURIComponent(fileId)}`),
};

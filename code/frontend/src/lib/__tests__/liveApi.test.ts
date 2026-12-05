import { afterEach, describe, expect, it, vi } from 'vitest';
import { liveApi, routes } from '../api/liveApi';
import { ApiError } from '../api/errors';
import { fixtureApi } from '../api/fixtureApi';

const ok = (body: unknown, init: ResponseInit = {}) => new Response(JSON.stringify(body), { status: 200, headers: { 'content-type': 'application/json' }, ...init });
const stub = (impl: (url: string, init?: RequestInit) => Promise<Response>) => vi.stubGlobal('fetch', vi.fn(impl));
afterEach(() => vi.unstubAllGlobals());

describe('live API adapter', () => {
  it('calls the proposed routes under the configured base URL', async () => {
    const f = vi.fn(async (_u: string) => ok({ catalog_version: '1', defects: [], profiles: [] }));
    vi.stubGlobal('fetch', f);
    await liveApi.getCatalog();
    expect(f.mock.calls[0]![0]).toBe('/api/catalog');
    expect(routes.runFile('r 1', 'data:orders')).toBe('/runs/r%201/files/data%3Aorders');
  });

  it('maps the error envelope to typed ApiErrors', async () => {
    stub(async () => new Response(JSON.stringify({ error: { code: 'bad_schema', message: 'Entity missing', details: { path: 'entities' } } }), { status: 422 }));
    const e = await liveApi.getCleanPreview({} as never).catch((x) => x);
    expect(e).toBeInstanceOf(ApiError);
    expect(e).toMatchObject({ kind: 'validation', code: 'bad_schema', message: 'Entity missing', details: { path: 'entities' } });
    stub(async () => new Response('nope', { status: 404 }));
    expect(await liveApi.getRunStatus({ runId: 'x', startedAt: 0 }).catch((x) => x)).toMatchObject({ kind: 'not-found' });
    stub(async () => new Response('boom', { status: 500 }));
    expect(await liveApi.getCatalog().catch((x) => x)).toMatchObject({ kind: 'server' });
  });

  it('reports an unreachable backend as a network error', async () => {
    stub(async () => { throw new TypeError('failed'); });
    expect(await liveApi.getCatalog().catch((x) => x)).toMatchObject({ kind: 'network' });
  });

  it('rejects responses that do not match the expected shape', async () => {
    stub(async () => ok({ nope: true }));
    const e = await liveApi.getRunStatus({ runId: 'x', startedAt: 0 }).catch((x) => x);
    expect(e).toMatchObject({ kind: 'server', code: 'bad-response' });
  });

  it('stamps previews and results as live and run status as not simulated', async () => {
    stub(async (url) => ok(url.endsWith('/status') ? { runId: 'r', state: 'running', progress: 0.5, stages: [], rowsDone: 1, rowsTotal: 2, elapsedMs: 3 } : { tables: [], notes: [], findings: [], counts: { bad: 0, anomaly: 0, boundary_valid: 0 } }));
    expect((await liveApi.getDefectPreview({} as never)).source).toBe('live');
    expect((await liveApi.getRunStatus({ runId: 'r', startedAt: 0 })).simulated).toBe(false);
  });

  it('starts runs, defaulting startedAt, and posts the request body', async () => {
    const f = vi.fn(async (_u: string, _i?: RequestInit) => ok({ runId: 'run-1' }));
    vi.stubGlobal('fetch', f);
    const h = await liveApi.startRun({ mode: 'etl', schema: {} as never, scenario: {} as never });
    expect(h.runId).toBe('run-1');
    expect(typeof h.startedAt).toBe('number');
    expect(JSON.parse(f.mock.calls[0]![1]!.body as string).mode).toBe('etl');
  });

  it('sends exact backend defect ids for run and preview, boundary rules included (the server splits boundary_cases)', async () => {
    const ids = ['NULL_VALUE', 'BOUNDARY_VALUE', 'ARRAY_DUPLICATE_ITEMS', 'UNKNOWN_FIELD', 'MALFORMED_JSON', 'WRONG_CONTENT_TYPE', 'MISSING_REQUIRED_HEADER', 'IDEMPOTENCY_REPLAY', 'BATCH_SIZE_VIOLATION', 'RESPONSE_CONTRACT_BREAK'];
    const scenario = { defects: ids.map((defectId, i) => ({ id: `R${i}`, defectId, entity: 'e' })) } as never;
    for (const call of [() => liveApi.startRun({ mode: 'api', schema: {} as never, scenario }), () => liveApi.getDefectPreview({ mode: 'api', schema: {} as never, scenario })]) {
      const f = vi.fn(async (_u: string, _i?: RequestInit) => ok({ runId: 'r', tables: [], findings: [], counts: {} }));
      vi.stubGlobal('fetch', f);
      await call().catch(() => undefined);
      expect(JSON.parse(f.mock.calls[0]![1]!.body as string).scenario.defects.map((d: { defectId: string }) => d.defectId)).toEqual(ids);
    }
  });

  it('reads downloads as JSON envelope or raw text with Content-Disposition', async () => {
    stub(async () => ok({ filename: 'a.csv', mime: 'text/csv', content: 'x,y' }));
    expect(await liveApi.getFile({ runId: 'r', startedAt: 0 }, 'etl', 'f')).toEqual({ filename: 'a.csv', mime: 'text/csv', content: 'x,y' });
    stub(async () => new Response('a,b', { headers: { 'content-type': 'text/csv; charset=utf-8', 'content-disposition': 'attachment; filename="orders.csv"' } }));
    expect(await liveApi.getFile({ runId: 'r', startedAt: 0 }, 'etl', 'f')).toEqual({ filename: 'orders.csv', mime: 'text/csv', content: 'a,b' });
  });

  it('implements every method the fixture implementation has (same contract)', () => {
    expect(Object.keys(liveApi).sort()).toEqual(Object.keys(fixtureApi).sort());
  });
});

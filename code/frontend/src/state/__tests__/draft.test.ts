import { describe, expect, it } from 'vitest';
import { EMPTY_DRAFT, canEnter, draftReducer, firstBlocking, stepCheck, type Draft } from '../draft';
import type { CanonicalSchema } from '@/lib/types';
import type { Scenario } from '@/lib/api';

const schema: CanonicalSchema = { schema_id: 's', entities: [{ name: 'orders', primary_key: ['id'], fields: [{ name: 'id', type: 'string' }] }], relationships: [], rules: [] };
const scenario: Scenario = { profileId: 'valid', seed: '1', volume: { orders: 5 }, badPct: 5, anomalyPct: 0, boundaryPct: 0, defects: [], formats: ['csv'], dateFrom: '2026-01-01', dateTo: '2026-02-01' };
const full: Draft = { mode: 'etl', schema, schemaSource: { kind: 'sample', name: 'x' }, scenario, cleanConfirmed: true, defectsConfirmed: true, run: { runId: 'fx-etl-1', startedAt: 1 }, runDone: true };

describe('step gating', () => {
  it('blocks every step beyond Start until a mode is chosen', () => {
    expect(stepCheck('start', EMPTY_DRAFT).ok).toBe(false);
    expect(canEnter('schema', EMPTY_DRAFT).ok).toBe(false);
    expect(canEnter('start', EMPTY_DRAFT).ok).toBe(true);
  });
  it('walks forward as inputs become valid', () => {
    let d = draftReducer(EMPTY_DRAFT, { type: 'setMode', mode: 'etl' });
    expect(canEnter('schema', d).ok).toBe(true);
    expect(canEnter('clean-preview', d).ok).toBe(false);
    d = draftReducer(d, { type: 'setSchema', schema, source: { kind: 'sample', name: 's' } });
    expect(canEnter('clean-preview', d).ok).toBe(true);
    expect(canEnter('scenario', d).ok).toBe(false);
    d = draftReducer(d, { type: 'confirmClean', value: true });
    expect(canEnter('scenario', d).ok).toBe(true);
    expect(canEnter('defect-preview', d).ok).toBe(false);
    d = draftReducer(d, { type: 'setScenario', scenario });
    expect(canEnter('defect-preview', d).ok).toBe(true);
    expect(canEnter('generate', d).ok).toBe(false);
    d = draftReducer(d, { type: 'confirmDefects', value: true });
    expect(canEnter('generate', d).ok).toBe(true);
    expect(canEnter('results', d).ok).toBe(false);
    d = draftReducer(d, { type: 'setRun', run: { runId: 'r', startedAt: 1 } });
    d = draftReducer(d, { type: 'runDone', value: true });
    expect(canEnter('validate', d).ok).toBe(true);
  });
  it('reports the first blocking step and reason', () => {
    expect(firstBlocking('results', { ...full, scenario: { ...scenario, seed: '' } })).toBe('scenario');
    expect(canEnter('validate', { ...full, schema: { ...schema, entities: [] } }).reasons[0]).toMatch(/^Schema:/);
  });
});

describe('draft invalidation and preservation', () => {
  it('editing the schema invalidates downstream confirmations and the run but keeps the scenario', () => {
    const d = draftReducer(full, { type: 'patchSchema', schema: { ...schema, title: 'x' } });
    expect(d.cleanConfirmed).toBe(false);
    expect(d.defectsConfirmed).toBe(false);
    expect(d.run).toBeNull();
    expect(d.scenario).toEqual(scenario);
    expect(d.mode).toBe('etl');
  });
  it('editing the scenario keeps schema and clean confirmation, drops the run', () => {
    const d = draftReducer(full, { type: 'setScenario', scenario: { ...scenario, seed: '2' } });
    expect(d.cleanConfirmed).toBe(true);
    expect(d.defectsConfirmed).toBe(false);
    expect(d.runDone).toBe(false);
    expect(d.schema).toBe(schema);
  });
  it('changing mode resets, re-selecting the same mode does not', () => {
    expect(draftReducer(full, { type: 'setMode', mode: 'etl' })).toBe(full);
    expect(draftReducer(full, { type: 'setMode', mode: 'api' })).toEqual({ ...EMPTY_DRAFT, mode: 'api' });
  });
  it('a designer edit marks a sample schema as designed', () => {
    expect(draftReducer(full, { type: 'patchSchema', schema }).schemaSource?.kind).toBe('designed');
  });
});

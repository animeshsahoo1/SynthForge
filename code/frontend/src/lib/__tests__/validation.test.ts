import { describe, expect, it } from 'vitest';
import { validateScenario, validateSchema } from '../validation';
import type { CanonicalSchema } from '../types';
import type { Scenario } from '../api';

const schema = (over: Partial<CanonicalSchema['entities'][number]> = {}): CanonicalSchema => ({
  schema_id: 's', entities: [{ name: 'orders', primary_key: ['id'], fields: [{ name: 'id', type: 'string' }], ...over }], relationships: [], rules: [],
});
const sc = (o: Partial<Scenario> = {}): Scenario => ({ profileId: 'valid', seed: '1', volume: { orders: 10 }, badPct: 5, anomalyPct: 2, boundaryPct: 0, defects: [], formats: ['csv'], dateFrom: '2026-01-01', dateTo: '2026-02-01', ...o });

describe('validateSchema', () => {
  it('accepts a minimal schema', () => expect(validateSchema(schema())).toEqual([]));
  it('requires a schema', () => expect(validateSchema(null)).toHaveLength(1));
  it('flags duplicate fields, bad names, bad ranges, bad regex', () => {
    const s = schema({ fields: [{ name: 'id', type: 'string' }, { name: 'id', type: 'string' }, { name: '1x', type: 'integer', min: 5, max: 1 }, { name: 'p', type: 'string', pattern: '([' }] });
    const msgs = validateSchema(s).map((i) => i.message).join('|');
    expect(msgs).toMatch(/Duplicate field/);
    expect(msgs).toMatch(/starting with a letter/);
    expect(msgs).toMatch(/Minimum is greater/);
    expect(msgs).toMatch(/regular expression/);
  });
  it('requires enum values for categories, item type for arrays, fields for objects', () => {
    const s = schema({ fields: [{ name: 'c', type: 'category' }, { name: 'a', type: 'array' }, { name: 'o', type: 'object' }] });
    expect(validateSchema(s).map((i) => i.message)).toEqual(expect.arrayContaining([expect.stringMatching(/allowed value/), expect.stringMatching(/item type/), expect.stringMatching(/nested object/)]));
  });
  it('checks primary key fields and relationships', () => {
    const s = schema({ primary_key: ['nope'] });
    s.relationships = [{ relationship_id: 'R1', parent: 'orders', child: 'ghost', cardinality: 'one_to_many' }];
    const m = validateSchema(s).map((i) => i.message).join('|');
    expect(m).toMatch(/does not exist/);
    expect(m).toMatch(/unknown entity "ghost"/);
  });
  it('validates nested object fields recursively', () => {
    const s = schema({ fields: [{ name: 'loc', type: 'object', fields: [{ name: 'lat', type: 'decimal', min: 90, max: -90 }] }] });
    expect(validateSchema(s).some((i) => i.path === 'orders.loc.lat')).toBe(true);
  });
});

describe('validateScenario', () => {
  const s = schema();
  it('accepts a good scenario', () => expect(validateScenario(sc(), s)).toEqual([]));
  it('requires seed, volumes, formats and valid dates', () => {
    const m = validateScenario(sc({ seed: ' ', volume: { orders: 0 }, formats: [], dateFrom: '2026-03-01' }), s).map((i) => i.message).join('|');
    expect(m).toMatch(/seed/);
    expect(m).toMatch(/1 to 1,000,000/);
    expect(m).toMatch(/output format/);
    expect(m).toMatch(/after the end date/);
  });
  it('rejects mixes over 100% and out-of-range percentages', () => {
    expect(validateScenario(sc({ badPct: 80, anomalyPct: 30 }), s).map((i) => i.path)).toContain('mix');
    expect(validateScenario(sc({ badPct: -1 }), s).map((i) => i.path)).toContain('badPct');
  });
  it('rejects fractional volumes', () => expect(validateScenario(sc({ volume: { orders: 2.5 } }), s)).toHaveLength(1));
});

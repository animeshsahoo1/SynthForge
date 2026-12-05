import { describe, expect, it } from 'vitest';
import { preflight, resolveBudget, roundHalfUp } from '../budget';
import type { Scenario } from '../api';
import type { Catalog } from '../types';

const catalog = { catalog_version: '1', defects: [
  { defect_id: 'INVALID_ENUM', name: 'Invalid enum', class: 'bad' }, { defect_id: 'OUTLIER', name: 'Outlier', class: 'anomaly' }, { defect_id: 'BOUNDARY_VALUE', name: 'Boundary', class: 'boundary_valid' },
] } as unknown as Catalog;
const sc = (o: Partial<Scenario> = {}): Scenario => ({ profileId: 'p', seed: '1', volume: { orders: 80 }, badPct: 0, anomalyPct: 0, boundaryPct: 0, defects: [], formats: ['csv'], dateFrom: '2026-01-01', dateTo: '2026-02-01', ...o });

describe('budget maths', () => {
  it('rounds half up (FAQ Q19)', () => {
    expect(roundHalfUp(9.6)).toBe(10);
    expect(roundHalfUp(0.48)).toBe(0);
    expect(roundHalfUp(2.5)).toBe(3);
    expect(roundHalfUp(0.5)).toBe(1);
  });
  it('12% of 80 is 10 and 8% of 6 rounds to zero with a warning', () => {
    const l = resolveBudget(sc({ badPct: 12 }), catalog)[0]!;
    expect(l.planned).toBe(10);
    expect(l.formula).toBe('12% × 80 = 9.6 → 10');
    const z = sc({ volume: { orders: 6 }, badPct: 8, defects: [{ id: 'D1', defectId: 'INVALID_ENUM', entity: 'orders' }] });
    expect(resolveBudget(z, catalog)[0]!.roundsToZero).toBe(true);
    expect(preflight(z, catalog, [{ name: 'orders', fields: [] }]).some((w) => /rounds to 0/.test(w.text))).toBe(true);
  });
  it('entity override beats dataset; explicit rule counts win over the budget', () => {
    const s = sc({ badPct: 10, entityMix: { orders: { badPct: 25 } }, defects: [{ id: 'D1', defectId: 'INVALID_ENUM', entity: 'orders', count: 30 }] });
    const l = resolveBudget(s, catalog)[0]!;
    expect(l.level).toBe('entity');
    expect(l.budget).toBe(20);
    expect(l.planned).toBe(30);
    expect(preflight(s, catalog, [{ name: 'orders', fields: [] }]).some((w) => /Explicit rule counts win/.test(w.text))).toBe(true);
  });
  it('blocks when deliberate rows exceed the rows available and flags a mix without rules', () => {
    const s = sc({ volume: { orders: 10 }, badPct: 60, anomalyPct: 50 });
    const w = preflight(s, catalog, [{ name: 'orders', fields: [] }]);
    expect(w.some((x) => x.severity === 'error' && /exceed 10 rows/.test(x.text))).toBe(true);
    expect(w.some((x) => /no bad defect rule/.test(x.text))).toBe(true);
  });
  it('flags rules for unknown entities/fields and formats that cannot hold bad data', () => {
    const s = sc({ badPct: 10, formats: ['sql_insert'], defects: [{ id: 'D1', defectId: 'INVALID_ENUM', entity: 'ghost' }, { id: 'D2', defectId: 'INVALID_ENUM', entity: 'orders', field: 'nope' }] });
    const t = preflight(s, catalog, [{ name: 'orders', fields: [{ name: 'id' }] }]).map((x) => x.text).join('|');
    expect(t).toMatch(/"ghost"/);
    expect(t).toMatch(/orders\.nope/);
    expect(t).toMatch(/SQL INSERT holds typed values/);
  });
});

describe('budget with no rule to plant the rows', () => {
  const ents = [{ name: 'orders', fields: [] }, { name: 'items', fields: [] }];
  const texts = (s: Scenario) => preflight(s, catalog, ents).map((w) => w.text).join('|');
  it('warns when an entity has a bad budget but no rule targets it', () => {
    const s = sc({ volume: { orders: 80, items: 50 }, badPct: 10, defects: [{ id: 'D1', defectId: 'INVALID_ENUM', entity: 'orders' }] });
    expect(texts(s)).toMatch(/items: 5 of the 5 bad rows in the budget have no rule/);
    expect(texts(s)).not.toMatch(/orders: .* have no rule/);
  });
  it('warns when only counted rules exist and the rest of the budget has no rule', () => {
    const s = sc({ badPct: 10, defects: [{ id: 'D1', defectId: 'INVALID_ENUM', entity: 'orders', count: 3 }] });
    expect(texts(s)).toMatch(/orders: 5 of the 8 bad rows .* \(rules with counts cover 3\)/);
  });
  it('is quiet when a rule without a count can take the rest', () => {
    const s = sc({ badPct: 10, defects: [{ id: 'D1', defectId: 'INVALID_ENUM', entity: 'orders', count: 3 }, { id: 'D2', defectId: 'INVALID_ENUM', entity: 'orders' }] });
    expect(texts(s)).not.toMatch(/have no rule/);
  });
});

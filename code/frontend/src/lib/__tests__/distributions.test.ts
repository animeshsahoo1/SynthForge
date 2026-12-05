import { describe, expect, it } from 'vitest';
import { describeDistribution, distributionProblem, freshRule, kindsFor, optionsOf, resolveKey, targets } from '../distributions';
import { validateScenario } from '../validation';
import type { CanonicalSchema, Field } from '../types';
import type { Scenario } from '../api/contract';

const schema: CanonicalSchema = {
  schema_id: 's', entities: [
    { name: 'orders', primary_key: ['id'], fields: [
      { name: 'id', type: 'string', required: true },
      { name: 'qty', type: 'integer', min: 1, max: 20 },
      { name: 'price', type: 'decimal', min: 1, max: 500, scale: 2 },
      { name: 'status', type: 'category', enum: ['NEW', 'PAID', 'SHIPPED'] },
      { name: 'rush', type: 'boolean' },
      { name: 'placed', type: 'date' },
      { name: 'seen_at', type: 'timestamp' },
      { name: 'note', type: 'string', max_length: 40 },
      { name: 'tags', type: 'array', items: { type: 'string' }, min_items: 0, max_items: 3 },
      { name: 'where', type: 'object', fields: [{ name: 'lat', type: 'decimal', min: -90, max: 90 }] }] },
    { name: 'lines', primary_key: ['id'], fields: [{ name: 'id', type: 'string' }, { name: 'qty', type: 'integer' }] }],
  relationships: [], rules: [],
};
const single: CanonicalSchema = { ...schema, entities: [schema.entities[0]!] };

describe('distribution targets', () => {
  it('lists scalar fields, nested fields by path, and array lengths', () => {
    const keys = targets(schema).map((t) => t.key);
    expect(keys).toContain('orders.qty');
    expect(keys).toContain('orders.where.lat');
    expect(keys).toContain('orders.tags.count');
    expect(keys).not.toContain('orders.where');
    expect(keys).not.toContain('orders.tags');
  });
  it('resolves a bare field only in a one-entity schema, as the backend does', () => {
    expect(resolveKey(single, 'qty')?.key).toBe('orders.qty');
    expect(resolveKey(single, 'tags.count')?.key).toBe('orders.tags.count');
    expect(resolveKey(schema, 'qty')).toBeUndefined();
    expect(resolveKey(schema, 'lines.qty')?.entity).toBe('lines');
    expect(resolveKey(schema, 'orders.nope')).toBeUndefined();
  });
  it('offers each type of field only the distributions that make sense', () => {
    const kind = (n: string) => kindsFor(targets(schema).find((t) => t.key === `orders.${n}`)!.field);
    expect(kind('qty')).toEqual(['uniform', 'normal', 'weighted', 'sequential', 'skewed']);
    expect(kind('status')).toEqual(['weighted']);
    expect(kind('rush')).toEqual(['weighted']);
    expect(kind('placed')).toEqual(['uniform']);
    expect(kind('note')).toEqual([]);            // a plain string would only produce values that break its pattern
    expect(kind('tags.count')).toContain('weighted');
  });
  it('takes the options of a category or a boolean', () => {
    const f = (n: string): Field => targets(schema).find((t) => t.key === `orders.${n}`)!.field;
    expect(optionsOf(f('status'))).toEqual(['NEW', 'PAID', 'SHIPPED']);
    expect(optionsOf(f('rush'))).toEqual(['true', 'false']);
    expect(optionsOf(f('qty'))).toEqual([]);
  });
});

describe('distribution checks (the same rules as the backend)', () => {
  const t = (n: string) => targets(schema).find((x) => x.key === `orders.${n}`)!;
  it('a fresh rule of every kind is valid', () => {
    for (const [n, kind] of [['qty', 'uniform'], ['qty', 'normal'], ['qty', 'weighted'], ['qty', 'sequential'], ['qty', 'skewed'], ['price', 'normal'],
      ['status', 'weighted'], ['rush', 'weighted'], ['placed', 'uniform'], ['seen_at', 'uniform'], ['tags.count', 'uniform']] as const) {
      const r = freshRule(t(n), kind);
      if (kind === 'weighted' && n === 'qty') r.weights = { 1: 1, 5: 3 };
      expect(distributionProblem(r, schema), `${n} ${kind}`).toBeNull();
    }
  });
  it.each([
    [{ type: 'normal', mean: 5, stddev: 0 }, /standard deviation/],
    [{ type: 'normal', stddev: 2 }, /mean/],
    [{ type: 'skewed', min: 9, max: 3, decay: 0.9 }, /above the largest/],
    [{ type: 'skewed', min: 1, max: 9, decay: 0 }, /decay/],
    [{ type: 'sequential' }, /start/],
    [{ type: 'weighted', weights: {} }, /at least one value/],
    [{ type: 'weighted', weights: { 1: -1 } }, /0 or more/],
    [{ type: 'weighted', weights: { 1: 0, 2: 0 } }, /above 0/],
    [{ type: 'weighted', weights: { 99: 1 } }, /outside the field's range/],
    [{ type: 'weighted', weights: { x: 1 } }, /not an allowed value/],
    [{ type: 'uniform', min: 50, max: 60 }, /does not overlap/],
  ])('refuses %j', (rule, message) => {
    expect(distributionProblem({ key: 'orders.qty', ...rule } as never, schema)).toMatch(message);
  });
  it('refuses a weight on a value a category does not allow, a kind that does not fit, and an unknown field', () => {
    expect(distributionProblem({ key: 'orders.status', type: 'weighted', weights: { LOST: 1 } }, schema)).toMatch(/not an allowed value/);
    expect(distributionProblem({ key: 'orders.status', type: 'normal', mean: 1, stddev: 1 }, schema)).toMatch(/does not fit/);
    expect(distributionProblem({ key: 'orders.ghost', type: 'uniform' }, schema)).toMatch(/not a field/);
  });
  it('lets an optional category be left blank by weight, but not a required one', () => {
    const optional: CanonicalSchema = { ...single, entities: [{ ...single.entities[0]!, fields: [{ name: 'diet', type: 'category', enum: ['A', 'B'] }, { name: 'tier', type: 'category', required: true, enum: ['X'] }] }] };
    expect(distributionProblem({ key: 'diet', type: 'weighted', weights: { '': 5, A: 3, B: 2 } }, optional)).toBeNull();
    expect(distributionProblem({ key: 'tier', type: 'weighted', weights: { '': 1, X: 1 } }, optional)).toMatch(/cannot be left blank/);
  });
  it('leaves an optional-parent distribution to its relationship', () => {
    expect(distributionProblem({ key: 'lines.id', type: 'optional_parent', relationship: 'R', null_rate: 0.1 }, schema)).toBeNull();
  });
  it('describes a rule in one line', () => {
    expect(describeDistribution({ key: 'k', type: 'weighted', weights: { A: 3, B: 1 } })).toBe('A 3 · B 1');
    expect(describeDistribution({ key: 'k', type: 'normal', mean: 5, stddev: 2, min: 1 })).toBe('mean 5, sd 2, between 1 and …');
    expect(describeDistribution({ key: 'k', type: 'sequential', start: 100 })).toBe('from 100, step 1');
  });
});

describe('distributions in the scenario check', () => {
  const base: Scenario = { profileId: 'valid', seed: '1', volume: { orders: 10, lines: 10 }, badPct: 0, anomalyPct: 0, boundaryPct: 0, defects: [], formats: ['csv'], dateFrom: '2026-01-01', dateTo: '2026-12-31' };
  it('passes with none, with a good one, and an older draft without the field', () => {
    expect(validateScenario(base, schema)).toEqual([]);
    expect(validateScenario({ ...base, distributions: [{ key: 'orders.qty', type: 'normal', mean: 5, stddev: 2 }] }, schema)).toEqual([]);
  });
  it('blocks a broken one and a field with two', () => {
    const bad = validateScenario({ ...base, distributions: [{ key: 'orders.qty', type: 'normal', mean: 5, stddev: -1 }, { key: 'orders.qty', type: 'uniform' }] }, schema);
    expect(bad.map((i) => i.message).join(' | ')).toMatch(/standard deviation/);
    expect(bad.map((i) => i.message).join(' | ')).toMatch(/two distributions/);
  });
});

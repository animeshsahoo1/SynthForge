import type { DistributionRule } from './api/contract';
import type { CanonicalSchema, Field } from './types';

/** The five value distributions of requirement 5, plus the key-related one the sample configs use. */
export const DIST_KINDS = ['uniform', 'normal', 'weighted', 'sequential', 'skewed'] as const;
export type DistKind = (typeof DIST_KINDS)[number];

export const DIST_LABEL: Record<string, string> = {
  uniform: 'Uniform (every value equally likely)', normal: 'Normal (bell curve around a mean)', weighted: 'Weighted (chosen values, chosen odds)',
  sequential: 'Sequential (start, then step by step)', skewed: 'Skewed (small values most likely)', optional_parent: 'Optional parent (set by a relationship)',
};

export interface Target { key: string; entity: string; path: string; field: Field }

const SCALAR = (f: Field) => f.type !== 'object' && f.type !== 'array';

/** Every field a distribution can shape: scalar fields (nested ones by dotted path) and array lengths (``tags.count``). */
export function targets(schema: CanonicalSchema): Target[] {
  const out: Target[] = [];
  const walk = (entity: string, fields: Field[], prefix: string) => {
    for (const f of fields) {
      const path = `${prefix}${f.name}`;
      if (f.type === 'object') walk(entity, f.fields ?? [], `${path}.`);
      else if (f.type === 'array') out.push({ key: `${entity}.${path}.count`, entity, path: `${path}.count`, field: { name: `${f.name}.count`, type: 'integer', min: f.min_items ?? 0, max: f.max_items ?? (f.min_items ?? 0) + 3 } });
      else if (SCALAR(f)) out.push({ key: `${entity}.${path}`, entity, path, field: f });
    }
  };
  for (const e of schema.entities) walk(e.name, e.fields, '');
  return out;
}

/** Resolve a config key the way the backend does: ``entity.field``, or a bare ``field`` in a one-entity schema. */
export function resolveKey(schema: CanonicalSchema, key: string): Target | undefined {
  const all = targets(schema);
  const exact = all.find((t) => t.key === key);
  if (exact) return exact;
  if (schema.entities.length === 1) return all.find((t) => t.key === `${schema.entities[0]!.name}.${key}`);
  return undefined;
}

export const isNumeric = (f: Field) => f.type === 'integer' || f.type === 'decimal';
const hasValues = (f: Field) => !!f.enum?.length || f.type === 'boolean';

/** Which distributions make sense for a field. A plain string has none: it would only produce values that break its pattern. */
export function kindsFor(f: Field): DistKind[] {
  if (isNumeric(f)) return ['uniform', 'normal', 'weighted', 'sequential', 'skewed'];
  if (f.type === 'date' || f.type === 'timestamp') return ['uniform'];
  if (hasValues(f)) return ['weighted'];
  return [];
}

export function optionsOf(f: Field): string[] {
  if (f.type === 'boolean') return ['true', 'false'];
  return (f.enum ?? []).map(String);
}

/** A new rule of a kind, with settings taken from the field's own limits. */
export function freshRule(t: Target, kind: DistKind): DistributionRule {
  const f = t.field;
  const base = { key: t.key, type: kind } as DistributionRule;
  const lo = typeof f.min === 'number' ? f.min : 0, hi = typeof f.max === 'number' ? f.max : lo + 100;
  switch (kind) {
    case 'normal': return { ...base, mean: Math.round(((lo + hi) / 2) * 100) / 100, stddev: Math.max(1, Math.round(((hi - lo) / 6) * 100) / 100), ...(f.min !== undefined ? { min: lo } : {}), ...(f.max !== undefined ? { max: hi } : {}) };
    case 'sequential': return { ...base, start: lo || 1, step: 1 };
    case 'skewed': return { ...base, min: Math.ceil(lo), max: Math.floor(hi), decay: 0.9 };
    case 'weighted': return { ...base, weights: Object.fromEntries(optionsOf(f).map((o) => [o, 1])) };
    default: return f.type === 'timestamp' ? { ...base, start: typeof f.min === 'string' ? f.min : '2026-01-01T00:00:00Z', end: typeof f.max === 'string' ? f.max : '2026-12-31T23:59:59Z', step_minutes: 1 } : { ...base };
  }
}

const num = (v: unknown): v is number => typeof v === 'number' && Number.isFinite(v);

/** Why a distribution cannot be used, or null. Mirrors ``_check_distributions`` in the backend (generate/check.py). */
export function distributionProblem(r: DistributionRule, schema: CanonicalSchema): string | null {
  const t = resolveKey(schema, r.key);
  if (!t) return `${r.key} is not a field of this schema.`;
  if (r.type === 'optional_parent') return null;                              // set by a relationship, kept as it is
  const f = t.field;
  if (!kindsFor(f).includes(r.type as DistKind)) return `${r.type} does not fit a ${f.type} field.`;
  switch (r.type) {
    case 'normal':
      if (!num(r.mean)) return 'enter the mean.';
      if (!num(r.stddev) || r.stddev <= 0) return 'the standard deviation must be above 0.';
      break;
    case 'sequential':
      if (!num(r.start)) return 'enter the number to start from.';
      if (r.step !== undefined && !num(r.step)) return 'the step must be a number.';
      break;
    case 'skewed':
      if (!num(r.min) || !num(r.max)) return 'enter the smallest and largest value.';
      if (r.min > r.max) return 'the smallest value is above the largest.';
      if (!num(r.decay) || r.decay <= 0) return 'decay must be above 0 (0.9 favours small values; 1 is flat).';
      break;
    case 'weighted': {
      const w = r.weights ?? {};
      const entries = Object.entries(w);
      if (!entries.length) return 'add at least one value with a weight.';
      if (entries.some(([, v]) => !num(v) || v < 0)) return 'weights must be numbers of 0 or more.';
      if (entries.every(([, v]) => v === 0)) return 'at least one weight must be above 0.';
      const allowed = optionsOf(f);
      if (entries.some(([k]) => k === '') && f.required) return 'a required field cannot be left blank.';
      const bad = entries.find(([k]) => k !== '' && (allowed.length ? !allowed.includes(k) : f.type === 'integer' ? !/^-?\d+$/.test(k) : f.type === 'decimal' ? Number.isNaN(Number(k)) : false));
      if (bad) return `"${bad[0]}" is not an allowed value for ${f.name}.`;
      if (isNumeric(f)) {
        const out = entries.find(([k]) => (num(f.min) && Number(k) < f.min) || (num(f.max) && Number(k) > f.max));
        if (out) return `${out[0]} is outside the field's range ${f.min ?? '…'} to ${f.max ?? '…'}.`;
      }
      break;
    }
    case 'uniform':
      if (f.type === 'timestamp' && (r.start !== undefined || r.end !== undefined) && (typeof r.start !== 'string' || typeof r.end !== 'string')) return 'enter both the start and the end time.';
      break;
    default:
  }
  if (isNumeric(f) && ['uniform', 'normal', 'skewed'].includes(r.type)) {
    const lows = [r.min, f.min].filter(num), highs = [r.max, f.max].filter(num);
    if (lows.length && highs.length && Math.max(...lows) > Math.min(...highs)) return `the range ${r.min ?? '…'} to ${r.max ?? '…'} does not overlap the field's ${f.min ?? '…'} to ${f.max ?? '…'}.`;
  }
  return null;
}

/** One line for the list. */
export function describeDistribution(r: DistributionRule): string {
  switch (r.type) {
    case 'weighted': return Object.entries(r.weights ?? {}).map(([k, v]) => `${k || '(blank)'} ${v}`).join(' · ');
    case 'normal': return `mean ${r.mean}, sd ${r.stddev}${r.min !== undefined || r.max !== undefined ? `, between ${r.min ?? '…'} and ${r.max ?? '…'}` : ''}`;
    case 'sequential': return `from ${r.start}, step ${r.step ?? 1}`;
    case 'skewed': return `${r.min} to ${r.max}, decay ${r.decay}`;
    case 'optional_parent': return `${r.relationship}: ${Math.round(Number(r.null_rate ?? 0) * 100)}% have no parent`;
    default: return r.start !== undefined ? `${r.start} to ${r.end}` : r.min !== undefined || r.max !== undefined ? `${r.min ?? '…'} to ${r.max ?? '…'}` : 'across the field\'s own range';
  }
}

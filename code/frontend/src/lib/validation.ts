import type { CanonicalSchema, Field } from './types';
import type { Scenario } from './api/contract';

export interface Issue { path: string; message: string; entity?: string; field?: string }

const IDENT = /^[A-Za-z][A-Za-z0-9_]*$/;

function checkField(f: Field, entity: string, prefix: string, out: Issue[]) {
  const path = `${entity}.${prefix}${f.name}`;
  const add = (message: string) => out.push({ path, message, entity, field: `${prefix}${f.name}` });
  if (!f.name?.trim()) return add('Field name is required.');
  if (!IDENT.test(f.name)) add('Use letters, digits and underscores, starting with a letter.');
  const num = (v: unknown): v is number => typeof v === 'number' && !Number.isNaN(v);
  if (num(f.min) && num(f.max) && f.min > f.max) add('Minimum is greater than maximum.');
  if (num(f.min_length) && num(f.max_length) && f.min_length > f.max_length) add('Minimum length is greater than maximum length.');
  if (num(f.min_length) && f.min_length < 0) add('Minimum length cannot be negative.');
  if (num(f.min_items) && num(f.max_items) && f.min_items > f.max_items) add('Minimum items is greater than maximum items.');
  if (f.pattern) { try { new RegExp(f.pattern); } catch { add('Pattern is not a valid regular expression.'); } }
  if (f.type === 'category' && !(f.enum && f.enum.length)) add('A category needs at least one allowed value.');
  if (f.enum && new Set(f.enum).size !== f.enum.length) add('Allowed values must be unique.');
  if (f.type === 'array' && !f.items?.type) add('An array needs an item type.');
  if (f.type === 'object') {
    if (!f.fields?.length) add('A nested object needs at least one field.');
    const seen = new Set<string>();
    for (const c of f.fields ?? []) {
      if (seen.has(c.name)) out.push({ path: `${path}.${c.name}`, message: 'Duplicate field name.', entity, field: `${prefix}${f.name}.${c.name}` });
      seen.add(c.name);
      checkField(c, entity, `${prefix}${f.name}.`, out);
    }
  }
}

/** Schema-designer validation (requirement 1). Empty array means the schema may proceed. */
export function validateSchema(schema: CanonicalSchema | null): Issue[] {
  const out: Issue[] = [];
  if (!schema) return [{ path: 'schema', message: 'No schema yet. Load a sample, upload one or design one.' }];
  if (!schema.schema_id?.trim()) out.push({ path: 'schema_id', message: 'Schema id is required.' });
  if (!schema.entities.length) out.push({ path: 'entities', message: 'Add at least one entity.' });
  const names = new Set<string>();
  for (const e of schema.entities) {
    if (!e.name?.trim() || !IDENT.test(e.name)) out.push({ path: e.name || 'entity', message: 'Entity name is required (letters, digits, underscores).', entity: e.name });
    if (names.has(e.name)) out.push({ path: e.name, message: 'Duplicate entity name.', entity: e.name });
    names.add(e.name);
    if (!e.fields.length) out.push({ path: e.name, message: 'An entity needs at least one field.', entity: e.name });
    const fn = new Set<string>();
    for (const f of e.fields) {
      if (fn.has(f.name)) out.push({ path: `${e.name}.${f.name}`, message: 'Duplicate field name.', entity: e.name, field: f.name });
      fn.add(f.name);
      checkField(f, e.name, '', out);
    }
    for (const k of e.primary_key ?? []) if (!e.fields.some((f) => f.name === k)) out.push({ path: `${e.name}.${k}`, message: `Primary key field "${k}" does not exist.`, entity: e.name, field: k });
  }
  for (const r of schema.relationships) {
    for (const side of [r.parent, r.child]) if (!names.has(side)) out.push({ path: r.relationship_id, message: `Relationship ${r.relationship_id} refers to unknown entity "${side}".` });
  }
  return out;
}

const ISO = /^\d{4}-\d{2}-\d{2}$/;
/** Scenario validation (requirements 5 to 8). */
export function validateScenario(s: Scenario | null, schema: CanonicalSchema | null): Issue[] {
  const out: Issue[] = [];
  if (!s) return [{ path: 'scenario', message: 'Scenario is not configured yet.' }];
  if (!s.seed.trim()) out.push({ path: 'seed', message: 'Enter a seed (a number or any text, for example "2026-11").' });
  for (const e of schema?.entities ?? []) {
    const v = s.volume[e.name];
    if (v === undefined || !Number.isInteger(v) || v < 1 || v > 1_000_000) out.push({ path: `volume.${e.name}`, message: `${e.name}: enter a whole number from 1 to 1,000,000.`, entity: e.name });
  }
  for (const [k, v] of [['badPct', s.badPct], ['anomalyPct', s.anomalyPct], ['boundaryPct', s.boundaryPct]] as const) {
    if (typeof v !== 'number' || Number.isNaN(v) || v < 0 || v > 100) out.push({ path: k, message: 'Percentages must be between 0 and 100.' });
  }
  if (s.badPct + s.anomalyPct + s.boundaryPct > 100) out.push({ path: 'mix', message: 'Bad, anomaly and boundary percentages add up to more than 100.' });
  if (!s.formats.length) out.push({ path: 'formats', message: 'Choose at least one output format.' });
  if (!ISO.test(s.dateFrom) || !ISO.test(s.dateTo)) out.push({ path: 'dates', message: 'Enter the date range as YYYY-MM-DD.' });
  else if (s.dateFrom > s.dateTo) out.push({ path: 'dates', message: 'The start date is after the end date.' });
  return out;
}

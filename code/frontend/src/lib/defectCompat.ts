import type { CanonicalSchema, Catalog, DefectSpec, Entity, Field } from './types';

/**
 * Which catalog defects fit which mode, entity and field.
 * Everything is derived from the catalog's own `compatible_types` and `targeting` text, so a new
 * catalog entry works without a code change. (The X marks in DEFECT_LIST.md only show what the sample
 * configs use; they are not a compatibility matrix.)
 */
export type ModeKey = 'etl' | 'pipeline' | 'api' | 'form';

const text = (d: DefectSpec) => String(d.compatible_types ?? '').toLowerCase();
const target = (d: DefectSpec) => String(d.targeting ?? '').toLowerCase();

/* Mirrors the backend's eligibility rules (code/src/synthforge/defects/planner/eligibility.py, providers/api.py).
   The catalog JSON has no mode field, so these few id sets are the only hard-coded part. */
const API_ONLY = new Set(['ARRAY_DUPLICATE_ITEMS', 'UNKNOWN_FIELD', 'MALFORMED_JSON', 'WRONG_CONTENT_TYPE', 'MISSING_REQUIRED_HEADER', 'RESPONSE_CONTRACT_BREAK', 'IDEMPOTENCY_REPLAY', 'BATCH_SIZE_VIOLATION']);
const ROW_COUNT = new Set(['DUPLICATE_RECORD', 'DUPLICATE_KEY', 'ORPHAN_RECORD']); // not available in API mode: each request is one body

/** Defect ids go through unchanged; this is only about what to offer. */
export function modesOf(d: DefectSpec): ModeKey[] {
  const t = text(d);
  if (API_ONLY.has(d.defect_id) || /api mode|request body|response body/.test(t)) return ['api'];
  if (/event stream/.test(t) || /batch/.test(target(d))) return ['pipeline'];
  return ROW_COUNT.has(d.defect_id) ? ['etl', 'pipeline', 'form'] : ['etl', 'pipeline', 'api', 'form'];
}

/** True when the rule needs a field; false when it acts on a whole record, relationship, rule or batch. */
export const targetsField = (d: DefectSpec) => /^field/.test(target(d));

export const CLASS_LABEL: Record<string, string> = {
  bad: 'Bad: invalid, must fail validation',
  anomaly: 'Anomaly: valid, must be flagged',
  boundary_valid: 'Boundary: valid, must pass',
};

const CONSTRAINTS = ['min', 'max', 'min_length', 'max_length', 'pattern', 'enum', 'min_items', 'max_items'] as const;

function clauseFits(clause: string, f: Field, e: Entity, s: CanonicalSchema): boolean {
  const c = clause.trim();
  if (/^all/.test(c)) return true;
  if (/foreign key field/.test(c)) return s.relationships.some((r) => r.child === e.name && (r.child_key ?? []).includes(f.name));
  if (/constrained field/.test(c)) return CONSTRAINTS.some((k) => f[k] !== undefined);
  if (/numeric or category/.test(c)) return ['integer', 'decimal', 'category'].includes(f.type);
  if (/^array/.test(c)) {
    if (f.type !== 'array') return false;
    if (/array of category/.test(c)) return f.items?.type === 'category';
    if (/min_items or max_items/.test(c)) return f.min_items !== undefined || f.max_items !== undefined;
    return true;
  }
  const m = /^(string|text|integer|decimal|boolean|date|timestamp|uuid|email|url|category|object)\b/.exec(c);
  if (!m) return true; // wording we do not understand: offer it rather than hide it
  if (f.type !== m[1]) return false;
  if (/with a pattern/.test(c)) return !!f.pattern;
  if (/with min_length/.test(c)) return f.min_length !== undefined;
  return true;
}

/** Backend value-type tables where it has them (they are slightly wider than the catalog text). */
const TYPES: Record<string, string[]> = {
  BLANK_VALUE: ['string', 'text', 'category', 'email', 'url'],
  INVALID_TYPE: ['integer', 'decimal', 'boolean', 'date', 'timestamp', 'uuid', 'email', 'url'],
  MALFORMED_DATE: ['date', 'timestamp'],
  OUT_OF_RANGE: ['integer', 'decimal', 'date', 'timestamp', 'array'],
  EXCESSIVE_LENGTH: ['string', 'text', 'email', 'url'],
  ILLEGAL_CHARACTERS: ['string', 'text'],
  INVALID_ENUM: ['category', 'array', 'string'],
  VALUE_OUTLIER: ['integer', 'decimal'],
  ARRAY_DUPLICATE_ITEMS: ['array'],
};
const REQUIRED_ONLY = new Set(['NULL_VALUE', 'BLANK_VALUE', 'MISSING_FIELD']);

const summedChildKeys = (s: CanonicalSchema, entity: string): Set<string> => {
  const out = new Set<string>();
  for (const r of s.rules) {
    if (r.type !== 'derived_sum') continue;
    const rel = s.relationships.find((x) => x.relationship_id === r['relationship']);
    if (rel?.child === entity) (rel.child_key ?? []).forEach((k) => out.add(k));
  }
  return out;
};
const protectedFields = (s: CanonicalSchema, entity: string): Set<string> => {
  const out = summedChildKeys(s, entity);
  for (const r of s.relationships) if (r.parent === entity) (r.parent_key ?? []).forEach((k) => out.add(k));
  return out;
};
const derivedTargets = (s: CanonicalSchema, entity: string) =>
  new Set(s.rules.filter((r) => r.entity === entity && (r.type === 'derived_product' || r.type === 'derived_sum')).map((r) => String(r['target'])));

export function fieldFits(d: DefectSpec, f: Field, e: Entity, s: CanonicalSchema): boolean {
  if (!targetsField(d)) return false;
  const id = d.defect_id;
  const t = text(d).replace(/\(.*?\)/g, ' ');
  if (TYPES[id] ? !TYPES[id]!.includes(f.type) : !t.split(',').some((clause) => clauseFits(clause, f, e, s))) return false;
  if (REQUIRED_ONLY.has(id) && !f.required) return false;
  if (id !== 'BROKEN_FOREIGN_KEY' && protectedFields(s, e.name).has(f.name)) return false;
  if ((id === 'VALUE_OUTLIER' || id === 'BOUNDARY_VALUE') && (e.primary_key?.includes(f.name) || derivedTargets(s, e.name).has(f.name))) return false;
  if (id === 'BROKEN_FOREIGN_KEY' && summedChildKeys(s, e.name).has(f.name)) return false;
  if (id === 'ILLEGAL_CHARACTERS' && !f.pattern) return false;
  if (id === 'EXCESSIVE_LENGTH' && f.max_length === undefined) return false;
  if (id === 'ARRAY_DUPLICATE_ITEMS' && !f['unique_items']) return false;
  if (id === 'INVALID_ENUM' && !(f.enum?.length || (f.items as { enum?: unknown[] } | undefined)?.enum?.length)) return false;
  if (id === 'OUT_OF_RANGE') {
    const bounded = f.type === 'array' ? f.min_items !== undefined || f.max_items !== undefined : f.min !== undefined || f.max !== undefined;
    if (!bounded) return false;
  }
  return true;
}

export function entityFits(d: DefectSpec, e: Entity, s: CanonicalSchema): boolean {
  const id = d.defect_id;
  if (id === 'DUPLICATE_KEY') return !!e.primary_key?.length;
  if (id === 'ORPHAN_RECORD') return s.relationships.length > 0;
  if (id === 'INCONSISTENT_FIELD_COMBINATION') return s.rules.some((r) => r.entity === e.name);
  if (targetsField(d)) return e.fields.some((f) => fieldFits(d, f, e, s));
  return true;
}

export const fieldsFor = (d: DefectSpec, e: Entity | undefined, s: CanonicalSchema) => (e ? e.fields.filter((f) => fieldFits(d, f, e, s)) : []);

/** Defects worth offering for this mode and entity, in catalog order. */
export function defectsFor(catalog: Catalog | undefined, mode: ModeKey | undefined, schema: CanonicalSchema, entity: string): DefectSpec[] {
  const e = schema.entities.find((x) => x.name === entity);
  return (catalog?.defects ?? []).filter((d) => (!mode || modesOf(d).includes(mode)) && (!e || entityFits(d, e, schema)));
}

/** "entity.field" names a defect can land on in this schema, for display. */
export function applicableFields(d: DefectSpec, schema: CanonicalSchema): string[] {
  return schema.entities.flatMap((e) => (targetsField(d) ? fieldsFor(d, e, schema).map((f) => `${e.name}.${f.name}`) : entityFits(d, e, schema) ? [e.name] : []));
}

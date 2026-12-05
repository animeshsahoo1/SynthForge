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

/** Why a defect cannot be planted on this field, in the backend's terms (planner/eligibility.py), or null when it fits. */
export function fieldMisfit(d: DefectSpec, f: Field, e: Entity, s: CanonicalSchema): string | null {
  if (!targetsField(d)) return 'acts on a whole record, not a field';
  const id = d.defect_id;
  const t = text(d).replace(/\(.*?\)/g, ' ');
  if (TYPES[id] ? !TYPES[id]!.includes(f.type) : !t.split(',').some((clause) => clauseFits(clause, f, e, s))) return `type ${f.type} not supported`;
  if (REQUIRED_ONLY.has(id) && !f.required) return 'optional, so no check would fail';
  if (id !== 'BROKEN_FOREIGN_KEY' && protectedFields(s, e.name).has(f.name)) return 'a key other tables rely on, changing it would cascade';
  if ((id === 'VALUE_OUTLIER' || id === 'BOUNDARY_VALUE') && e.primary_key?.includes(f.name)) return 'primary key';
  if ((id === 'VALUE_OUTLIER' || id === 'BOUNDARY_VALUE') && derivedTargets(s, e.name).has(f.name)) return 'derived from other fields, would be recalculated';
  if (id === 'BROKEN_FOREIGN_KEY' && summedChildKeys(s, e.name).has(f.name)) return 'links a summed total, the parent total would break too';
  if (id === 'ILLEGAL_CHARACTERS' && !f.pattern) return 'no pattern';
  if (id === 'EXCESSIVE_LENGTH' && f.max_length === undefined) return 'no max_length';
  if (id === 'ARRAY_DUPLICATE_ITEMS' && !f['unique_items']) return 'array does not require unique items';
  if (id === 'INVALID_ENUM' && !(f.enum?.length || (f.items as { enum?: unknown[] } | undefined)?.enum?.length)) return 'no enumeration';
  if (id === 'OUT_OF_RANGE') {
    const bounded = f.type === 'array' ? f.min_items !== undefined || f.max_items !== undefined : f.min !== undefined || f.max !== undefined;
    if (!bounded) return 'no limits';
  }
  return null;
}
export const fieldFits = (d: DefectSpec, f: Field, e: Entity, s: CanonicalSchema) => fieldMisfit(d, f, e, s) === null;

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

/**
 * Why no defect of this class can be planted on this entity (so the rows requested for it will be a shortfall),
 * or null when at least one fits. Mirrors the backend's "never applies" reasons.
 */
export function explainNoFit(catalog: Catalog | undefined, mode: ModeKey | undefined, schema: CanonicalSchema, entity: string, cls: string): string | null {
  const e = schema.entities.find((x) => x.name === entity);
  if (!catalog || !e) return null;
  const candidates = catalog.defects.filter((d) => d.class === cls && (!mode || modesOf(d).includes(mode)));
  if (candidates.length === 0) return `the catalog has no ${cls} defect for this mode`;
  if (candidates.some((d) => entityFits(d, e, schema))) return null;
  return candidates.map((d) => {
    if (!targetsField(d)) return `${d.defect_id}: needs ${d.defect_id === 'INCONSISTENT_FIELD_COMBINATION' ? 'a schema rule on' : d.defect_id === 'DUPLICATE_KEY' ? 'a primary key on' : 'a relationship for'} ${entity}`;
    const reasons = e.fields.map((f) => ({ f, why: fieldMisfit(d, f, e, schema) ?? '' }));
    const real = reasons.filter((x) => !x.why.startsWith('type '));
    if (real.length === 0) return `${d.defect_id}: no field of ${e.name} has a supported type (${String(d.compatible_types)})`;
    return `${d.defect_id}: ${real.slice(0, 5).map((x) => `${x.f.name} (${x.why})`).join('; ')}${real.length > 5 ? `; +${real.length - 5} more` : ''}; other fields have an unsupported type`;
  }).join(' | ');
}

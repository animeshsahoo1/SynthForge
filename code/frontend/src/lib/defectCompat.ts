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

/** Defect ids go through unchanged; this is only about what to offer. */
export function modesOf(d: DefectSpec): ModeKey[] {
  const t = text(d);
  if (/api mode|request body|response body/.test(t)) return ['api'];
  if (/event stream/.test(t) || /batch/.test(target(d))) return ['pipeline'];
  if (d.class === 'boundary_valid') return ['form'];
  return ['etl', 'pipeline', 'api', 'form'];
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

export function fieldFits(d: DefectSpec, f: Field, e: Entity, s: CanonicalSchema): boolean {
  const t = text(d).replace(/\(.*?\)/g, ' ');
  if (!targetsField(d)) return false;
  return t.split(',').some((clause) => clauseFits(clause, f, e, s));
}

export function entityFits(d: DefectSpec, e: Entity, s: CanonicalSchema): boolean {
  const t = text(d);
  if (/primary key/.test(t) && !targetsField(d)) return !!e.primary_key?.length;
  if (/^relationship/.test(t)) return s.relationships.some((r) => r.parent === e.name || r.child === e.name);
  if (/cross-field or derived rule/.test(t)) return s.rules.some((r) => r.entity === e.name);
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

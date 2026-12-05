import type { CanonicalSchema, Entity, Field, FieldType, Relationship, Rule } from '@/lib/types';

const clone = <T,>(v: T): T => structuredClone(v);

export function uniqueName(base: string, taken: string[]): string {
  if (!taken.includes(base)) return base;
  let i = 2;
  while (taken.includes(`${base}_${i}`)) i++;
  return `${base}_${i}`;
}

export const newField = (taken: string[], type: FieldType = 'string'): Field => ({ name: uniqueName('field', taken), type, required: false });

export function blankSchema(id = 'new_schema'): CanonicalSchema {
  return {
    canonical_version: '1.0', schema_id: id, schema_version: '1.0.0', title: 'New schema', description: '',
    entities: [{ name: 'records', primary_key: ['record_id'], fields: [{ name: 'record_id', type: 'string', required: true, pattern: '^REC-[0-9]{6}$', description: 'Record key.' }] }],
    relationships: [], rules: [],
  };
}

export function addEntity(s: CanonicalSchema): CanonicalSchema {
  const n = clone(s);
  const name = uniqueName('entity', n.entities.map((e) => e.name));
  n.entities.push({ name, primary_key: ['id'], fields: [{ name: 'id', type: 'string', required: true }] });
  return n;
}

export function removeEntity(s: CanonicalSchema, name: string): CanonicalSchema {
  const n = clone(s);
  n.entities = n.entities.filter((e) => e.name !== name);
  n.relationships = n.relationships.filter((r) => r.parent !== name && r.child !== name);
  n.rules = n.rules.filter((r) => r.entity !== name);
  return n;
}

export function renameEntity(s: CanonicalSchema, from: string, to: string): CanonicalSchema {
  const n = clone(s);
  for (const e of n.entities) if (e.name === from) e.name = to;
  for (const r of n.relationships) { if (r.parent === from) r.parent = to; if (r.child === from) r.child = to; }
  for (const r of n.rules) if (r.entity === from) r.entity = to;
  return n;
}

export function patchEntity(s: CanonicalSchema, name: string, patch: Partial<Entity>): CanonicalSchema {
  const n = clone(s);
  const e = n.entities.find((x) => x.name === name);
  if (e) Object.assign(e, patch);
  return n;
}

export function setField(s: CanonicalSchema, entity: string, index: number | null, field: Field): CanonicalSchema {
  const n = clone(s);
  const e = n.entities.find((x) => x.name === entity);
  if (!e) return n;
  if (index === null) { e.fields.push(field); return n; }
  const old = e.fields[index];
  e.fields[index] = field;
  if (old && old.name !== field.name && e.primary_key) e.primary_key = e.primary_key.map((k) => (k === old.name ? field.name : k));
  return old && old.name !== field.name ? renameFieldRefs(n, entity, old.name, field.name) : n;
}

export function removeField(s: CanonicalSchema, entity: string, index: number): CanonicalSchema {
  const n = clone(s);
  const e = n.entities.find((x) => x.name === entity);
  if (!e) return n;
  const [gone] = e.fields.splice(index, 1);
  if (gone && e.primary_key) e.primary_key = e.primary_key.filter((k) => k !== gone.name);
  return n;
}

export function togglePk(s: CanonicalSchema, entity: string, field: string): CanonicalSchema {
  const n = clone(s);
  const e = n.entities.find((x) => x.name === entity);
  if (!e) return n;
  const pk = new Set(e.primary_key ?? []);
  if (pk.has(field)) pk.delete(field); else pk.add(field);
  e.primary_key = e.fields.map((f) => f.name).filter((f) => pk.has(f));
  return n;
}

export function describeConstraints(f: Field): string {
  const p: string[] = [];
  if (f.min !== undefined || f.max !== undefined) p.push(`${f.min ?? '…'} to ${f.max ?? '…'}`);
  if (f.min_length !== undefined || f.max_length !== undefined) p.push(`${f.min_length ?? 0}–${f.max_length ?? '∞'} chars`);
  if (f.pattern) p.push(`pattern ${f.pattern}`);
  if (f.enum?.length) p.push(`${f.enum.length} values`);
  if (f.type === 'array') p.push(`items: ${f.items?.type ?? '?'}${f.min_items !== undefined || f.max_items !== undefined ? ` (${f.min_items ?? 0}–${f.max_items ?? '∞'})` : ''}`);
  if (f.type === 'object') p.push(`${f.fields?.length ?? 0} nested fields`);
  if (f.scale !== undefined) p.push(`scale ${f.scale}`);
  if (f.unique) p.push('unique');
  if (f.default !== undefined) p.push(`default ${String(f.default)}`);
  return p.join(' · ');
}

// ---- relationships and rules -------------------------------------------------------------------------

export function nextId(prefix: string, taken: string[]): string {
  let i = taken.length + 1;
  while (taken.includes(`${prefix}${String(i).padStart(2, '0')}`)) i++;
  return `${prefix}${String(i).padStart(2, '0')}`;
}

/** Add a relationship, or replace the one called ``replace``. */
export function saveRelationship(s: CanonicalSchema, rel: Relationship, replace?: string): CanonicalSchema {
  const n = clone(s);
  const at = replace ? n.relationships.findIndex((r) => r.relationship_id === replace) : -1;
  if (at >= 0) {
    n.relationships[at] = rel;
    if (replace !== rel.relationship_id) for (const r of n.rules) if (r.relationship === replace) r.relationship = rel.relationship_id;
  } else n.relationships.push(rel);
  return n;
}

/** Remove a relationship, and the rules that add up its lines (they cannot work without it). */
export function removeRelationship(s: CanonicalSchema, id: string): CanonicalSchema {
  const n = clone(s);
  n.relationships = n.relationships.filter((r) => r.relationship_id !== id);
  n.rules = n.rules.filter((r) => r.relationship !== id);
  return n;
}

export function saveRule(s: CanonicalSchema, rule: Rule, replace?: string): CanonicalSchema {
  const n = clone(s);
  const at = replace ? n.rules.findIndex((r) => r.rule_id === replace) : -1;
  if (at >= 0) n.rules[at] = rule; else n.rules.push(rule);
  return n;
}

export function removeRule(s: CanonicalSchema, id: string): CanonicalSchema {
  const n = clone(s);
  n.rules = n.rules.filter((r) => r.rule_id !== id);
  return n;
}

const names = (v: unknown) => (Array.isArray(v) ? v.join(', ') : String(v ?? '?'));

/** One plain sentence for a rule, used as its description when the user leaves it blank. */
export function describeRule(r: Rule): string {
  const op: Record<string, string> = { '>=': 'is on or after / at least', '>': 'is after / greater than', '<=': 'is on or before / at most', '<': 'is before / less than', '==': 'equals', '!=': 'differs from' };
  switch (r.type) {
    case 'compare': return `${r.left} ${op[String(r.operator)] ?? r.operator} ${r.right}.`;
    case 'derived_product': return `${r.target} equals ${(Array.isArray(r.operands) ? r.operands : []).join(' x ')}.`;
    case 'derived_sum': return `${r.target} equals the sum of ${r.child_field} over its ${r.relationship} lines.`;
    case 'conditional_required': {
      const when = (r.when ?? {}) as { field?: string; in?: unknown };
      return `${r.field} is required when ${when.field} is ${names(when.in)}${r.otherwise === 'must_be_empty' ? ', and empty otherwise' : ''}.`;
    }
    case 'min_age': return `${r.field} makes the person at least ${r.years} years old on ${r.reference}.`;
    case 'max_duration_minutes': return `${r.end} is at most ${r.value} minutes after ${r.start}.`;
    case 'status_dependent': {
      const cases = (Array.isArray(r.cases) ? r.cases : []) as { in?: string[]; required?: string[]; empty?: string[]; allowed?: Record<string, string[]> }[];
      return cases.map((c) => {
        const parts = [...(c.required?.length ? [`${c.required.join(', ')} required`] : []), ...(c.empty?.length ? [`${c.empty.join(', ')} empty`] : []),
          ...Object.entries(c.allowed ?? {}).map(([f, v]) => `${f} one of ${v.join('/')}`)];
        return `When ${r.field} is ${(c.in ?? []).join(' or ')}: ${parts.join('; ')}.`;
      }).join(' ');
    }
    default: return '';
  }
}

export const RULE_LABEL: Record<string, string> = {
  compare: 'Compare two fields', derived_product: 'Product of fields (total = a x b)', derived_sum: 'Sum of child lines (parent total)',
  conditional_required: 'Required or empty depending on another field', min_age: 'Minimum age on a date', max_duration_minutes: 'Maximum duration in minutes', status_dependent: 'What a status requires (fields filled, empty or limited)',
};

/** Keep relationships and rules pointing at a field after it is renamed. */
export function renameFieldRefs(s: CanonicalSchema, entity: string, from: string, to: string): CanonicalSchema {
  const n = clone(s);
  for (const r of n.relationships) {
    if (r.parent === entity && r.parent_key) r.parent_key = r.parent_key.map((k) => (k === from ? to : k));
    if (r.child === entity && r.child_key) r.child_key = r.child_key.map((k) => (k === from ? to : k));
  }
  for (const r of n.rules) {
    if (r.entity === entity) {
      for (const key of ['left', 'right', 'target', 'field', 'start', 'end', 'reference']) if (r[key] === from) r[key] = to;
      if (Array.isArray(r.operands)) r.operands = r.operands.map((o) => (o === from ? to : o));
      const when = r.when as { field?: string } | undefined;
      if (when && when.field === from) when.field = to;
    }
    const rel = n.relationships.find((x) => x.relationship_id === r.relationship);
    if (rel && rel.child === entity && r.child_field === from) r.child_field = to;
  }
  return n;
}

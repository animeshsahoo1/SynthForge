import type { CanonicalSchema, Entity, Field, FieldType } from '@/lib/types';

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
  return n;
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

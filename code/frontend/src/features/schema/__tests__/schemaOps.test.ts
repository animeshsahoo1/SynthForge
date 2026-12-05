import { describe, expect, it } from 'vitest';
import { addEntity, blankSchema, describeConstraints, patchEntity, removeEntity, removeField, renameEntity, setField, togglePk, uniqueName } from '../schemaOps';
import { validateSchema } from '@/lib/validation';
import type { CanonicalSchema } from '@/lib/types';

const base = (): CanonicalSchema => ({
  schema_id: 's', entities: [
    { name: 'a', primary_key: ['id'], fields: [{ name: 'id', type: 'string' }, { name: 'x', type: 'integer' }] },
    { name: 'b', primary_key: ['id'], fields: [{ name: 'id', type: 'string' }] },
  ],
  relationships: [{ relationship_id: 'R1', parent: 'a', child: 'b', cardinality: 'one_to_many' }],
  rules: [{ rule_id: 'R01', entity: 'b', type: 'compare' }],
});

describe('schema operations', () => {
  it('blank schema is valid', () => expect(validateSchema(blankSchema())).toEqual([]));
  it('generates unique names', () => expect(uniqueName('entity', ['entity', 'entity_2'])).toBe('entity_3'));
  it('adds a valid entity without mutating the input', () => {
    const s = base(); const n = addEntity(s);
    expect(s.entities).toHaveLength(2);
    expect(n.entities).toHaveLength(3);
    expect(validateSchema(n)).toEqual([]);
  });
  it('removing an entity drops its relationships and rules', () => {
    const n = removeEntity(base(), 'b');
    expect(n.relationships).toEqual([]);
    expect(n.rules).toEqual([]);
  });
  it('renaming an entity rewrites relationships and rules', () => {
    const n = renameEntity(base(), 'b', 'orders');
    expect(n.relationships[0]!.child).toBe('orders');
    expect(n.rules[0]!.entity).toBe('orders');
  });
  it('renaming a field keeps the primary key in sync, removing it drops it', () => {
    let n = setField(base(), 'a', 0, { name: 'a_id', type: 'string' });
    expect(n.entities[0]!.primary_key).toEqual(['a_id']);
    n = removeField(n, 'a', 0);
    expect(n.entities[0]!.primary_key).toEqual([]);
  });
  it('adds a field and toggles key membership in field order', () => {
    let n = setField(base(), 'a', null, { name: 'y', type: 'date' });
    n = togglePk(n, 'a', 'y');
    expect(n.entities[0]!.primary_key).toEqual(['id', 'y']);
    n = togglePk(n, 'a', 'id');
    expect(n.entities[0]!.primary_key).toEqual(['y']);
  });
  it('patches entity description', () => expect(patchEntity(base(), 'a', { description: 'd' }).entities[0]!.description).toBe('d'));
  it('summarises constraints', () => {
    expect(describeConstraints({ name: 'n', type: 'string', min_length: 1, max_length: 60, pattern: '^A' })).toBe('1–60 chars · pattern ^A');
    expect(describeConstraints({ name: 'n', type: 'array', items: { type: 'category' }, min_items: 1, max_items: 3 })).toBe('items: category (1–3)');
  });
});

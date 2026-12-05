import { describe, expect, it } from 'vitest';
import { addEntity, blankSchema, describeConstraints, describeRule, nextId, patchEntity, removeEntity, removeField, removeRelationship, removeRule, renameEntity, saveRelationship, saveRule, setField, togglePk, uniqueName } from '../schemaOps';
import { relationshipProblem, ruleProblem, validateSchema } from '@/lib/validation';
import type { CanonicalSchema } from '@/lib/types';

const base = (): CanonicalSchema => ({
  schema_id: 's', entities: [
    { name: 'a', primary_key: ['id'], fields: [{ name: 'id', type: 'string' }, { name: 'x', type: 'integer' }] },
    { name: 'b', primary_key: ['id'], fields: [{ name: 'id', type: 'string' }, { name: 'a_id', type: 'string' }, { name: 'opened', type: 'date' }, { name: 'closed', type: 'date' }] },
  ],
  relationships: [{ relationship_id: 'R1', parent: 'a', child: 'b', parent_key: ['id'], child_key: ['a_id'], cardinality: 'one_to_many' }],
  rules: [{ rule_id: 'R01', entity: 'b', type: 'compare', left: 'closed', operator: '>=', right: 'opened' }],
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


describe('relationships and rules', () => {
  const rel = { relationship_id: 'R2', parent: 'b', child: 'a', parent_key: ['id'], child_key: ['id'], cardinality: 'one_to_one' };
  it('adds, replaces and removes a relationship', () => {
    let n = saveRelationship(base(), rel);
    expect(n.relationships.map((r) => r.relationship_id)).toEqual(['R1', 'R2']);
    n = saveRelationship(n, { ...rel, relationship_id: 'REL9' }, 'R2');
    expect(n.relationships.map((r) => r.relationship_id)).toEqual(['R1', 'REL9']);
    expect(removeRelationship(n, 'REL9').relationships).toHaveLength(1);
  });
  it('removing a relationship removes the sum rules that use it', () => {
    const s = saveRule(base(), { rule_id: 'R02', entity: 'a', type: 'derived_sum', target: 'x', relationship: 'R1', child_field: 'a_id' });
    expect(removeRelationship(s, 'R1').rules.map((r) => r.rule_id)).toEqual(['R01']);
  });
  it('adds, replaces and removes a rule', () => {
    let n = saveRule(base(), { rule_id: 'R02', entity: 'a', type: 'min_age', field: 'x', reference: 'x', years: 16 });
    expect(n.rules).toHaveLength(2);
    n = saveRule(n, { ...n.rules[1]!, years: 18 }, 'R02');
    expect(n.rules[1]!.years).toBe(18);
    expect(removeRule(n, 'R02').rules).toHaveLength(1);
  });
  it('numbers new ids after the existing ones', () => {
    expect(nextId('R', ['R01', 'R02'])).toBe('R03');
    expect(nextId('REL', [])).toBe('REL01');
    expect(nextId('R', ['R02'])).toBe('R03');
  });
  it('renaming a field updates the keys and rules that name it', () => {
    const n = setField(base(), 'b', 3, { name: 'ended', type: 'date' });
    expect(n.rules[0]!.left).toBe('ended');
    const m = setField(base(), 'b', 1, { name: 'parent_ref', type: 'string' });
    expect(m.relationships[0]!.child_key).toEqual(['parent_ref']);
    expect(validateSchema(n)).toEqual([]);
    expect(validateSchema(m)).toEqual([]);
  });
  it('describes a rule in one sentence', () => {
    expect(describeRule(base().rules[0]!)).toBe('closed is on or after / at least opened.');
    expect(describeRule({ rule_id: 'R3', entity: 'a', type: 'derived_product', target: 't', operands: ['p', 'q'] })).toBe('t equals p x q.');
  });
});

describe('relationship and rule validation', () => {
  const s = base();
  it('accepts the sample relationship and rule', () => {
    expect(relationshipProblem(s.relationships[0]!, s)).toBeNull();
    expect(ruleProblem(s.rules[0]!, s)).toBeNull();
  });
  it('refuses a relationship with missing, mismatched or unknown keys', () => {
    const r = s.relationships[0]!;
    expect(relationshipProblem({ ...r, child_key: [] }, s)).toMatch(/key fields/);
    expect(relationshipProblem({ ...r, child_key: ['a_id', 'opened'] }, s)).toMatch(/1 key field.*2/);
    expect(relationshipProblem({ ...r, child_key: ['nope'] }, s)).toMatch(/does not exist/);
    expect(relationshipProblem({ ...r, child: 'a' }, s)).toMatch(/two different entities/);
  });
  it('flags a bad relationship and a bad rule in the whole-schema check', () => {
    const bad = { ...s, relationships: [{ ...s.relationships[0]!, child_key: [] }], rules: [{ rule_id: 'R09', entity: 'b', type: 'compare', left: 'opened', right: 'opened', operator: '>' }] };
    const messages = validateSchema(bad).map((i) => i.message).join(' | ');
    expect(messages).toMatch(/Relationship R1/);
    expect(messages).toMatch(/Rule R09.*must differ/);
  });
  it.each([
    [{ type: 'derived_product', target: 'x', operands: ['x', 'y'] }, /own operands|at least two/],
    [{ type: 'derived_sum', target: 'x', relationship: 'R1', child_field: 'nope' }, /child entity/],
    [{ type: 'conditional_required', field: 'x', when: { field: 'x', in: [] }, otherwise: 'must_be_empty' }, /at least one value/],
    [{ type: 'min_age', field: 'x', reference: 'x', years: 0 }, /minimum age/],
    [{ type: 'max_duration_minutes', start: 'x', end: 'x', value: 0 }, /maximum duration/],
    [{ type: 'mystery' }, /not supported/],
  ])('refuses an incomplete rule %#', (extra, message) => {
    expect(ruleProblem({ rule_id: 'R9', entity: 'a', ...extra } as never, s)).toMatch(message);
  });
  it('accepts a complete rule of each kind', () => {
    const ok = [
      { type: 'derived_product', entity: 'b', target: 'closed', operands: ['opened', 'a_id'] },
      { type: 'derived_sum', entity: 'a', target: 'x', relationship: 'R1', child_field: 'a_id' },
      { type: 'conditional_required', entity: 'b', field: 'closed', when: { field: 'a_id', in: ['q'] }, otherwise: 'may_be_empty' },
      { type: 'min_age', entity: 'b', field: 'opened', reference: 'closed', years: 16 },
      { type: 'max_duration_minutes', entity: 'b', start: 'opened', end: 'closed', value: 240 },
    ];
    for (const r of ok) expect(ruleProblem({ rule_id: 'R9', ...r } as never, s)).toBeNull();
  });
});

describe('status_dependent rule', () => {
  const s = base();
  const rule = (cases: unknown, field = 'a_id') => ({ rule_id: 'R9', entity: 'b', type: 'status_dependent', field, cases }) as never;
  it('accepts cases that require, empty or limit fields, and describes them', () => {
    const r = rule([{ in: ['x'], required: ['closed'] }, { in: ['y'], empty: ['closed'] }]);
    expect(ruleProblem(r, s)).toBeNull();
    expect(describeRule(r)).toBe('When a_id is x: closed required. When a_id is y: closed empty.');
  });
  it.each([
    [[], 'a_id', /at least one case/],
    [[{ in: [], required: ['closed'] }], 'a_id', /at least one status value/],
    [[{ in: ['x'] }], 'a_id', /required, empty or limited/],
    [[{ in: ['x'], required: ['closed'], empty: ['closed'] }], 'a_id', /both required and empty/],
    [[{ in: ['x'], required: ['a_id'] }], 'a_id', /status field itself/],
    [[{ in: ['x'], required: ['nope'] }], 'a_id', /does not exist/],
    [[{ in: ['x'], required: ['closed'] }], '', /status field/],
  ])('refuses an incomplete status rule %#', (cases, field, message) => {
    expect(ruleProblem(rule(cases, field as string), s)).toMatch(message);
  });
});

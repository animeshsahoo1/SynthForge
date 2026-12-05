import type { CanonicalSchema, Field, Relationship, Rule } from './types';
import type { Scenario } from './api/contract';
import { distributionProblem, resolveKey } from './distributions';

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
  const relIds = new Set<string>();
  for (const r of schema.relationships) {
    for (const side of [r.parent, r.child]) if (!names.has(side)) out.push({ path: r.relationship_id, message: `Relationship ${r.relationship_id} refers to unknown entity "${side}".` });
    if (relIds.has(r.relationship_id)) out.push({ path: r.relationship_id, message: `Relationship id ${r.relationship_id} is used twice.` });
    relIds.add(r.relationship_id);
    const problem = relationshipProblem(r, schema);
    if (problem && names.has(r.parent) && names.has(r.child)) out.push({ path: r.relationship_id, message: `Relationship ${r.relationship_id}: ${problem}` });
  }
  const ruleIds = new Set<string>();
  for (const r of schema.rules) {
    if (ruleIds.has(r.rule_id)) out.push({ path: r.rule_id, message: `Rule id ${r.rule_id} is used twice.` });
    ruleIds.add(r.rule_id);
    const problem = ruleProblem(r, schema);
    if (problem) out.push({ path: r.rule_id, message: `Rule ${r.rule_id} (${r.entity}): ${problem}`, entity: r.entity });
  }
  return out;
}

type Shape = Pick<CanonicalSchema, 'entities' | 'relationships'>;
const fieldsOf = (s: Shape, entity: string) => s.entities.find((e) => e.name === entity)?.fields ?? [];

/** Why a relationship cannot be used to generate data, or null. */
export function relationshipProblem(r: Relationship, s: Shape): string | null {
  if (!r.parent || !r.child) return 'choose a parent and a child entity.';
  if (r.parent === r.child) return 'a relationship needs two different entities.';
  const pk = r.parent_key ?? [], ck = r.child_key ?? [];
  if (!pk.length || !ck.length) return 'choose the key fields on both sides.';
  if (pk.length !== ck.length) return `the parent has ${pk.length} key field(s) but the child has ${ck.length}.`;
  const miss = pk.find((k) => !fieldsOf(s, r.parent).some((f) => f.name === k)) ?? ck.find((k) => !fieldsOf(s, r.child).some((f) => f.name === k));
  if (miss) return `key field "${miss}" does not exist.`;
  if (r.cardinality !== 'one_to_one' && r.cardinality !== 'one_to_many') return 'cardinality must be one-to-one or one-to-many.';
  return null;
}

export interface StatusCase { in?: string[]; required?: string[]; empty?: string[]; allowed?: Record<string, string[]> }
export const OPERATORS = ['>=', '>', '<=', '<', '==', '!='] as const;
export const RULE_TYPES = ['compare', 'derived_product', 'derived_sum', 'conditional_required', 'min_age', 'max_duration_minutes', 'status_dependent'] as const;
export type RuleType = (typeof RULE_TYPES)[number];

/** Why a rule cannot be evaluated by the generator and validator, or null. Mirrors rules.definition_problem in the backend. */
export function ruleProblem(r: Rule, s: Shape): string | null {
  const own = fieldsOf(s, r.entity);
  if (!s.entities.some((e) => e.name === r.entity)) return `entity "${r.entity}" does not exist.`;
  const has = (n: unknown) => typeof n === 'string' && own.some((f) => f.name === n);
  const bad = (...keys: string[]) => keys.find((k) => !has(r[k]));
  let k: string | undefined;
  switch (r.type) {
    case 'compare':
      if ((k = bad('left', 'right'))) return `choose the ${k} field.`;
      if (r.left === r.right) return 'the two fields must differ.';
      return OPERATORS.includes(r.operator as never) ? null : 'choose a comparison.';
    case 'derived_product': {
      if ((k = bad('target'))) return 'choose the field that holds the result.';
      const ops = Array.isArray(r.operands) ? (r.operands as unknown[]) : [];
      if (ops.length < 2 || ops.some((o) => !has(o))) return 'choose at least two existing fields to multiply.';
      return ops.includes(r.target) ? 'the result field cannot be one of its own operands.' : null;
    }
    case 'derived_sum': {
      const rel = s.relationships.find((x) => x.relationship_id === r.relationship);
      if (!rel) return 'choose the relationship that links the lines to this entity.';
      if (rel.parent !== r.entity) return `the relationship must have ${r.entity} as its parent.`;
      if (bad('target')) return 'choose the field that holds the total.';
      return fieldsOf(s, rel.child).some((f) => f.name === r.child_field) ? null : 'choose the field to add up on the child entity.';
    }
    case 'conditional_required': {
      const when = (r.when ?? {}) as { field?: unknown; in?: unknown };
      if (bad('field')) return 'choose the field that is required.';
      if (!has(when.field)) return 'choose the field that decides.';
      if (!Array.isArray(when.in) || !when.in.length) return 'list at least one value that makes it required.';
      return r.otherwise === 'must_be_empty' || r.otherwise === 'may_be_empty' ? null : 'say what happens otherwise.';
    }
    case 'min_age':
      if ((k = bad('field', 'reference'))) return `choose the ${k === 'field' ? 'birth date' : 'reference date'} field.`;
      return typeof r.years === 'number' && r.years > 0 ? null : 'enter the minimum age in years.';
    case 'max_duration_minutes':
      if ((k = bad('start', 'end'))) return `choose the ${k} field.`;
      return typeof r.value === 'number' && r.value > 0 ? null : 'enter the maximum duration in minutes.';
    case 'status_dependent': {
      if (bad('field')) return 'choose the status field.';
      const cases = Array.isArray(r.cases) ? (r.cases as StatusCase[]) : [];
      if (!cases.length) return 'add at least one case.';
      for (const [i, c] of cases.entries()) {
        const n = `case ${i + 1}`;
        if (!Array.isArray(c.in) || !c.in.length) return `${n}: choose at least one status value.`;
        const req = c.required ?? [], emp = c.empty ?? [], allowed = c.allowed ?? {};
        if (!req.length && !emp.length && !Object.keys(allowed).length) return `${n}: say what is required, empty or limited.`;
        if ([...req, ...emp, ...Object.keys(allowed)].some((x) => !has(x))) return `${n}: a chosen field does not exist.`;
        if (req.some((x) => emp.includes(x))) return `${n}: a field cannot be both required and empty.`;
        if ([...req, ...emp, ...Object.keys(allowed)].includes(String(r.field))) return `${n}: the status field itself cannot be constrained.`;
        if (Object.values(allowed).some((v) => !Array.isArray(v) || !v.length)) return `${n}: a limited field needs at least one allowed value.`;
      }
      return null;
    }
    default:
      return `rule type "${String(r.type)}" is not supported.`;
  }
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
  const seen = new Set<string>();
  for (const d of s.distributions ?? []) {
    if (seen.has(d.key)) out.push({ path: `distributions.${d.key}`, message: `${d.key} has two distributions; keep one.` });
    seen.add(d.key);
    // a key the schema does not have is shown in the list and refused by the server for datasets; it does not block here
    const problem = schema && resolveKey(schema, d.key) ? distributionProblem(d, schema) : null;
    if (problem) out.push({ path: `distributions.${d.key}`, message: `Distribution ${d.key}: ${problem}` });
  }
  if (!s.formats.length) out.push({ path: 'formats', message: 'Choose at least one output format.' });
  if (!ISO.test(s.dateFrom) || !ISO.test(s.dateTo)) out.push({ path: 'dates', message: 'Enter the date range as YYYY-MM-DD.' });
  else if (s.dateFrom > s.dateTo) out.push({ path: 'dates', message: 'The start date is after the end date.' });
  return out;
}

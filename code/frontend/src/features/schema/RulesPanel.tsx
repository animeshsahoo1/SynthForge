import { useState } from 'react';
import { Badge, Button, Card, Dialog, Input, Select } from '@/components/ui';
import { IconPlus, IconTrash } from '@/components/icons';
import type { CanonicalSchema, Rule } from '@/lib/types';
import { OPERATORS, RULE_TYPES, ruleProblem, type RuleType, type StatusCase } from '@/lib/validation';
import { describeRule, nextId, removeRule, saveRule } from './schemaOps';

/** Cross-field and derived rules (requirement 10): the seven types the generator, defect engine and validator understand. */
export function RulesPanel({ schema, onChange }: { schema: CanonicalSchema; onChange: (s: CanonicalSchema) => void }) {
  const [editing, setEditing] = useState<{ replace?: string; rule: Rule } | null>(null);
  const add = () => setEditing({ rule: { rule_id: nextId('R', schema.rules.map((r) => r.rule_id)), entity: schema.entities[0]!.name, type: 'compare', operator: '>=', description: '' } });
  return (
    <Card>
      <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
        <h2 className="font-semibold">Rules</h2>
        <Button size="sm" onClick={add} disabled={!schema.entities.length}><IconPlus /> Add rule</Button>
      </div>
      {schema.rules.length === 0
        ? <p className="text-sm text-muted">No rules. Add one for things like "end is after start", "total equals the sum of its lines" or "a field is required when another has a value". Generated data follows every rule; defects can break them on purpose.</p>
        : (
          <ul className="space-y-1.5 text-sm">
            {schema.rules.map((r) => {
              const problem = ruleProblem(r, schema);
              return (
                <li key={r.rule_id} className="flex flex-wrap items-start gap-2">
                  <span className="font-mono">{r.rule_id}</span>
                  <Badge>{r.entity}</Badge>
                  <span className="min-w-0 flex-1">{r.description || describeRule(r)}{problem && <span className="ml-1 text-bad" role="alert">▲ {problem}</span>}</span>
                  <span className="whitespace-nowrap">
                    <Button size="sm" variant="ghost" aria-label={`Edit rule ${r.rule_id}`} onClick={() => setEditing({ replace: r.rule_id, rule: r })}>Edit</Button>
                    <Button size="sm" variant="ghost" aria-label={`Remove rule ${r.rule_id}`} onClick={() => onChange(removeRule(schema, r.rule_id))}><IconTrash /></Button>
                  </span>
                </li>
              );
            })}
          </ul>
        )}
      {editing && (
        <RuleEditor key={editing.replace ?? 'new'} schema={schema} initial={editing.rule} isNew={!editing.replace} onClose={() => setEditing(null)}
          onSave={(rule) => { onChange(saveRule(schema, rule, editing.replace)); setEditing(null); }} />
      )}
    </Card>
  );
}

const asList = (v: unknown): string[] => (Array.isArray(v) ? v.map(String) : []);
const num = (v: string): number | undefined => (v.trim() === '' || Number.isNaN(Number(v)) ? undefined : Number(v));
const fresh = (base: Pick<Rule, 'rule_id' | 'entity' | 'description'>, type: RuleType): Rule => {
  switch (type) {
    case 'compare': return { ...base, type, operator: '>=' };
    case 'derived_product': return { ...base, type, operands: [] };
    case 'derived_sum': return { ...base, type };
    case 'conditional_required': return { ...base, type, when: { field: '', in: [] }, otherwise: 'must_be_empty' };
    case 'min_age': return { ...base, type, years: 18 };
    case 'status_dependent': return { ...base, type, field: '', cases: [{ in: [], required: [] }] };
    default: return { ...base, type, value: 60 };
  }
};

const KIND: Record<string, string> = {
  compare: 'Compare two fields', derived_product: 'Product (a × b)', derived_sum: 'Sum of child lines',
  conditional_required: 'Required if…', min_age: 'Minimum age', max_duration_minutes: 'Maximum duration', status_dependent: 'Depends on status',
};
const OP_LABEL: Record<string, string> = { '>=': '≥', '>': '>', '<=': '≤', '<': '<', '==': '=', '!=': '≠' };

/** Multi-select as a row of toggle chips: wraps evenly, no wall of checkboxes. */
function Chips({ label, options, value, onChange, className }: { label: string; options: string[]; value: string[]; onChange: (v: string[]) => void; className?: string }) {
  return (
    <div className={className}>
      <div className="mb-1.5 text-[13px] font-medium text-ink">{label}</div>
      <div role="group" aria-label={label} className="flex flex-wrap gap-1.5">
        {options.length === 0 && <span className="text-[13px] text-faint">No fields to pick.</span>}
        {options.map((o) => {
          const on = value.includes(o);
          return (
            <button key={o} type="button" aria-pressed={on} onClick={() => onChange(on ? value.filter((x) => x !== o) : [...value, o])}
              className={'rounded-full border px-2.5 py-1 text-[13px] transition-colors ' + (on ? 'border-[var(--brand)] bg-[color-mix(in_srgb,var(--brand)_18%,transparent)] text-ink' : 'border-line text-muted hover:text-ink')}>
              {o}
            </button>
          );
        })}
      </div>
    </div>
  );
}

function RuleEditor({ schema, initial, isNew, onSave, onClose }: { schema: CanonicalSchema; initial: Rule; isNew: boolean; onSave: (r: Rule) => void; onClose: () => void }) {
  const [r, setR] = useState<Rule>(initial);
  const entity = schema.entities.find((e) => e.name === r.entity);
  const fields = entity?.fields ?? [];
  const names = fields.map((f) => f.name);
  const set = (patch: Record<string, unknown>) => setR((x) => ({ ...x, ...patch }));
  const problem = ruleProblem(r, schema);
  const pick = (label: string, key: string, options: string[] = names) => {
    const current = String(r[key] ?? '');
    const list = Array.from(new Set(['', ...options, current]));
    return <Select label={label} value={current} onChange={(e) => set({ [key]: e.target.value })}>{list.map((o) => <option key={o} value={o}>{o || 'Choose a field'}</option>)}</Select>;
  };
  const when = (r.when ?? { field: '', in: [] }) as { field: string; in: unknown };
  const whenField = fields.find((f) => f.name === when.field);
  const whenOptions = whenField?.enum ?? [];
  const sums = schema.relationships.filter((x) => x.parent === r.entity);
  const rel = sums.find((x) => x.relationship_id === r.relationship);
  const childNames = schema.entities.find((e) => e.name === rel?.child)?.fields.map((f) => f.name) ?? [];
  const numeric = fields.filter((f) => f.type === 'integer' || f.type === 'decimal').map((f) => f.name);
  const dated = fields.filter((f) => f.type === 'date' || f.type === 'timestamp').map((f) => f.name);
  const reset = (patch: { entity?: string; type?: RuleType }) =>
    setR(fresh({ rule_id: r.rule_id, entity: patch.entity ?? r.entity, description: '' }, patch.type ?? (r.type as RuleType)));

  return (
    <Dialog wide open onClose={onClose} title={isNew ? 'New rule' : `Edit rule ${initial.rule_id}`}
      footer={<><Button onClick={onClose}>Cancel</Button><Button variant="primary" disabled={!!problem} onClick={() => onSave(r === initial && r.description ? r : { ...r, description: describeRule(r) })}>Save rule</Button></>}>
      <div className="grid gap-3 sm:grid-cols-2">
        <Select label="Entity" value={r.entity} onChange={(e) => reset({ entity: e.target.value })}>{schema.entities.map((e) => <option key={e.name}>{e.name}</option>)}</Select>
        <Select label="Rule" value={String(r.type)} onChange={(e) => reset({ type: e.target.value as RuleType })}>
          {RULE_TYPES.map((t) => <option key={t} value={t}>{KIND[t] ?? t}</option>)}
        </Select>
      </div>

      <div className="mt-4 border-t border-line pt-4">
        {r.type === 'compare' && (
          <div className="grid gap-3 sm:grid-cols-[1fr_5.5rem_1fr]">
            {pick('Field', 'left')}
            <Select label="Must be" value={String(r.operator)} onChange={(e) => set({ operator: e.target.value })}>{OPERATORS.map((o) => <option key={o} value={o}>{OP_LABEL[o] ?? o}</option>)}</Select>
            {pick('Than field', 'right')}
          </div>
        )}

        {r.type === 'derived_product' && (
          <div className="grid gap-3">
            {pick('Total field', 'target', numeric.length ? numeric : names)}
            <Chips label="Equals these multiplied" options={(numeric.length ? numeric : names).filter((n) => n !== r.target)} value={asList(r.operands)} onChange={(v) => set({ operands: v })} />
          </div>
        )}

        {r.type === 'derived_sum' && (
          <div className="grid gap-3 sm:grid-cols-3">
            <Select label="Lines via" value={String(r.relationship ?? '')} onChange={(e) => set({ relationship: e.target.value, child_field: '' })} hint={sums.length ? undefined : `Add a relationship from ${r.entity} first.`}>
              {[''].concat(sums.map((x) => x.relationship_id)).map((o) => <option key={o} value={o}>{o ? sums.find((x) => x.relationship_id === o)!.child : 'Choose'}</option>)}
            </Select>
            {pick('Total field', 'target', numeric.length ? numeric : names)}
            {pick('Sum of', 'child_field', childNames)}
          </div>
        )}

        {r.type === 'conditional_required' && (
          <div className="grid gap-3 sm:grid-cols-2">
            {pick('Required field', 'field')}
            <Select label="When" value={when.field} onChange={(e) => set({ when: { field: e.target.value, in: [] } })}>
              {[''].concat(names).map((o) => <option key={o} value={o}>{o || 'Choose a field'}</option>)}
            </Select>
            {whenOptions.length > 0
              ? <Chips className="sm:col-span-2" label="Is one of" options={whenOptions} value={asList(when.in)} onChange={(v) => set({ when: { ...when, in: v } })} />
              : <Input className="sm:col-span-2" label="Is one of" placeholder="e.g. shipped, delivered" value={asList(when.in).join(', ')}
                  onChange={(e) => set({ when: { ...when, in: e.target.value.split(',').map((x) => x.trim()).filter(Boolean) } })} />}
            <Select className="sm:col-span-2" label="Otherwise" value={String(r.otherwise)} onChange={(e) => set({ otherwise: e.target.value })}>
              <option value="must_be_empty">Must be empty</option>
              <option value="may_be_empty">Can be anything</option>
            </Select>
          </div>
        )}

        {r.type === 'min_age' && (
          <div className="grid gap-3 sm:grid-cols-[1fr_1fr_7rem]">
            {pick('Birth date', 'field', dated.length ? dated : names)}
            {pick('Measured on', 'reference', dated.length ? dated : names)}
            <Input label="Min years" inputMode="numeric" value={r.years === undefined ? '' : String(r.years)} onChange={(e) => set({ years: num(e.target.value) })} />
          </div>
        )}

        {r.type === 'max_duration_minutes' && (
          <div className="grid gap-3 sm:grid-cols-[1fr_1fr_7rem]">
            {pick('Start', 'start', dated.length ? dated : names)}
            {pick('End', 'end', dated.length ? dated : names)}
            <Input label="Max minutes" inputMode="numeric" value={r.value === undefined ? '' : String(r.value)} onChange={(e) => set({ value: num(e.target.value) })} />
          </div>
        )}

        {r.type === 'status_dependent' && (() => {
          const statusFields = fields.filter((f) => f.enum?.length);
          const sf = fields.find((f) => f.name === r.field);
          const cases = (Array.isArray(r.cases) ? r.cases : []) as StatusCase[];
          const others = fields.filter((f) => f.name !== r.field);
          const enums = others.filter((f) => f.enum?.length);
          const setCase = (i: number, patch: Partial<StatusCase>) => set({ cases: cases.map((c, j) => {
            if (j !== i) return c;
            const n: Record<string, unknown> = { ...c, ...patch };
            for (const k of ['required', 'empty']) if (Array.isArray(n[k]) && !(n[k] as unknown[]).length) delete n[k];
            if (n.allowed && !Object.keys(n.allowed as object).length) delete n.allowed;
            return n as StatusCase;
          }) });
          return (
            <div className="grid gap-3">
              <Select label="Status field" value={String(r.field ?? '')} onChange={(e) => set({ field: e.target.value, cases: [{ in: [], required: [] }] })}
                hint={statusFields.length ? undefined : `${r.entity} has no field with a fixed list of values.`}>
                {[''].concat(statusFields.map((f) => f.name)).map((o) => <option key={o} value={o}>{o || 'Choose a field'}</option>)}
              </Select>
              {sf && cases.map((c, i) => (
                <div key={i} className="grid gap-3 rounded-xl border border-line p-3">
                  <div className="flex items-center justify-between text-[13px] font-medium text-ink">Case {i + 1}
                    <Button size="sm" variant="ghost" aria-label={`Remove case ${i + 1}`} onClick={() => set({ cases: cases.filter((_, j) => j !== i) })}><IconTrash /></Button>
                  </div>
                  <Chips label={`When ${sf.name} is`} options={sf.enum ?? []} value={c.in ?? []} onChange={(v) => setCase(i, { in: v })} />
                  <Chips label="Must be filled" options={others.map((f) => f.name)} value={c.required ?? []} onChange={(v) => setCase(i, { required: v })} />
                  <Chips label="Must be empty" options={others.map((f) => f.name)} value={c.empty ?? []} onChange={(v) => setCase(i, { empty: v })} />
                  {enums.map((f) => (
                    <Chips key={f.name} label={`${f.name} allowed`} options={f.enum ?? []} value={c.allowed?.[f.name] ?? []}
                      onChange={(v) => { const a = { ...(c.allowed ?? {}) }; if (v.length) a[f.name] = v; else delete a[f.name]; setCase(i, { allowed: a }); }} />
                  ))}
                </div>
              ))}
              {sf && <div><Button size="sm" onClick={() => set({ cases: [...cases, { in: [], required: [] }] })}><IconPlus /> Add case</Button></div>}
            </div>
          );
        })()}
      </div>

      {problem && <p role="alert" className="mt-4 text-[13px] text-muted">{problem.charAt(0).toUpperCase() + problem.slice(1)}</p>}
    </Dialog>
  );
}

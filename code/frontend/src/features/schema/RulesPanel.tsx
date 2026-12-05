import { useState } from 'react';
import { Badge, Button, Card, Checkbox, Dialog, Input, Select } from '@/components/ui';
import { IconPlus, IconTrash } from '@/components/icons';
import type { CanonicalSchema, Rule } from '@/lib/types';
import { OPERATORS, RULE_TYPES, ruleProblem, type RuleType, type StatusCase } from '@/lib/validation';
import { describeRule, nextId, removeRule, RULE_LABEL, saveRule } from './schemaOps';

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

function RuleEditor({ schema, initial, isNew, onSave, onClose }: { schema: CanonicalSchema; initial: Rule; isNew: boolean; onSave: (r: Rule) => void; onClose: () => void }) {
  const [r, setR] = useState<Rule>(initial);
  const entity = schema.entities.find((e) => e.name === r.entity);
  const fields = entity?.fields ?? [];
  const names = fields.map((f) => f.name);
  const set = (patch: Record<string, unknown>) => setR((x) => ({ ...x, ...patch }));
  const idTaken = schema.rules.some((x) => x.rule_id === r.rule_id && x.rule_id !== initial.rule_id);
  const problem = !r.rule_id.trim() ? 'Enter a rule id.' : idTaken ? 'This id is already used.' : ruleProblem(r, schema);
  const pick = (label: string, key: string, options: string[] = names) => {
    const current = String(r[key] ?? '');
    const list = Array.from(new Set(['', ...options, current]));
    return <Select label={label} value={current} onChange={(e) => set({ [key]: e.target.value })}>{list.map((o) => <option key={o} value={o}>{o || 'choose…'}</option>)}</Select>;
  };
  const when = (r.when ?? { field: '', in: [] }) as { field: string; in: unknown };
  const whenField = fields.find((f) => f.name === when.field);
  const whenOptions = whenField?.enum ?? [];
  const sums = schema.relationships.filter((x) => x.parent === r.entity);
  const rel = sums.find((x) => x.relationship_id === r.relationship);
  const childNames = schema.entities.find((e) => e.name === rel?.child)?.fields.map((f) => f.name) ?? [];
  const numeric = fields.filter((f) => f.type === 'integer' || f.type === 'decimal').map((f) => f.name);
  const dated = fields.filter((f) => f.type === 'date' || f.type === 'timestamp').map((f) => f.name);

  return (
    <Dialog wide open onClose={onClose} title={isNew ? 'New rule' : `Edit rule ${initial.rule_id}`}
      footer={<><Button onClick={onClose}>Cancel</Button><Button variant="primary" disabled={!!problem} onClick={() => onSave({ ...r, description: r.description?.trim() || describeRule(r) })}>Save rule</Button></>}>
      <div className="grid gap-3 sm:grid-cols-2">
        <Input label="Id" value={r.rule_id} onChange={(e) => set({ rule_id: e.target.value.trim() })} required />
        <Select label="Entity the rule applies to" value={r.entity} onChange={(e) => setR(fresh({ rule_id: r.rule_id, entity: e.target.value, description: r.description }, r.type as RuleType))}>{schema.entities.map((e) => <option key={e.name}>{e.name}</option>)}</Select>
        <Select className="sm:col-span-2" label="Kind of rule" value={String(r.type)} onChange={(e) => setR(fresh({ rule_id: r.rule_id, entity: r.entity, description: r.description }, e.target.value as RuleType))}>
          {RULE_TYPES.map((t) => <option key={t} value={t}>{RULE_LABEL[t]}</option>)}
        </Select>

        {r.type === 'compare' && <>
          {pick('Left field', 'left')}
          <Select label="Must be" value={String(r.operator)} onChange={(e) => set({ operator: e.target.value })}>{OPERATORS.map((o) => <option key={o}>{o}</option>)}</Select>
          {pick('Right field', 'right')}
        </>}

        {r.type === 'derived_product' && <>
          {pick('Result field (the total)', 'target', numeric.length ? numeric : names)}
          <fieldset className="rounded-md border border-line p-2">
            <legend className="px-1 text-[13px] font-medium">Multiply these fields</legend>
            <div className="flex flex-wrap gap-x-4">
              {(numeric.length ? numeric : names).filter((n) => n !== r.target).map((n) => (
                <Checkbox key={n} label={n} checked={asList(r.operands).includes(n)}
                  onChange={(e) => set({ operands: e.target.checked ? [...asList(r.operands), n] : asList(r.operands).filter((x) => x !== n) })} />
              ))}
            </div>
          </fieldset>
        </>}

        {r.type === 'derived_sum' && <>
          <Select label="Relationship to the lines" value={String(r.relationship ?? '')} onChange={(e) => set({ relationship: e.target.value, child_field: '' })} hint={sums.length ? undefined : `No relationship has ${r.entity} as its parent. Add one first.`}>
            {[''].concat(sums.map((x) => x.relationship_id)).map((o) => <option key={o} value={o}>{o ? `${o}: ${sums.find((x) => x.relationship_id === o)!.child}` : 'choose…'}</option>)}
          </Select>
          {pick(`Total field in ${r.entity}`, 'target', numeric.length ? numeric : names)}
          {pick(`Field to add up in ${rel?.child ?? 'the child'}`, 'child_field', childNames)}
        </>}

        {r.type === 'conditional_required' && <>
          {pick('Field that is required', 'field')}
          <Select label="…when this field" value={when.field} onChange={(e) => set({ when: { field: e.target.value, in: [] } })}>
            {[''].concat(names).map((o) => <option key={o} value={o}>{o || 'choose…'}</option>)}
          </Select>
          {whenOptions.length > 0 ? (
            <fieldset className="sm:col-span-2 rounded-md border border-line p-2">
              <legend className="px-1 text-[13px] font-medium">…has one of these values</legend>
              <div className="flex flex-wrap gap-x-4">
                {whenOptions.map((v) => (
                  <Checkbox key={v} label={v} checked={asList(when.in).includes(v)}
                    onChange={(e) => set({ when: { ...when, in: e.target.checked ? [...asList(when.in), v] : asList(when.in).filter((x) => x !== v) } })} />
                ))}
              </div>
            </fieldset>
          ) : (
            <Input className="sm:col-span-2" label="…has one of these values (comma separated)" value={asList(when.in).join(', ')}
              onChange={(e) => set({ when: { ...when, in: e.target.value.split(',').map((x) => x.trim()).filter(Boolean) } })} />
          )}
          <Select className="sm:col-span-2" label="When the condition is not met" value={String(r.otherwise)} onChange={(e) => set({ otherwise: e.target.value })}>
            <option value="must_be_empty">The field must be empty</option>
            <option value="may_be_empty">The field may be empty or filled</option>
          </Select>
        </>}

        {r.type === 'min_age' && <>
          {pick('Birth date field', 'field', dated.length ? dated : names)}
          {pick('Age is measured on this date field', 'reference', dated.length ? dated : names)}
          <Input label="Minimum age (years)" inputMode="numeric" value={r.years === undefined ? '' : String(r.years)} onChange={(e) => set({ years: num(e.target.value) })} />
        </>}

        {r.type === 'max_duration_minutes' && <>
          {pick('Start field', 'start', dated.length ? dated : names)}
          {pick('End field', 'end', dated.length ? dated : names)}
          <Input label="Longest allowed (minutes)" inputMode="numeric" value={r.value === undefined ? '' : String(r.value)} onChange={(e) => set({ value: num(e.target.value) })} />
        </>}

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
          const toggle = (list: string[] | undefined, v: string, on: boolean) => (on ? [...(list ?? []), v] : (list ?? []).filter((x) => x !== v));
          return <>
            <Select className="sm:col-span-2" label="Status field (the field whose value decides)" value={String(r.field ?? '')} onChange={(e) => set({ field: e.target.value, cases: [{ in: [], required: [] }] })}
              hint={statusFields.length ? undefined : `${r.entity} has no field with a list of allowed values to use as a status.`}>
              {[''].concat(statusFields.map((f) => f.name)).map((o) => <option key={o} value={o}>{o || 'choose…'}</option>)}
            </Select>
            {sf && cases.map((c, i) => (
              <fieldset key={i} className="sm:col-span-2 space-y-2 rounded-md border border-line p-2">
                <legend className="flex items-center gap-2 px-1 text-[13px] font-medium">Case {i + 1}
                  <Button size="sm" variant="ghost" aria-label={`Remove case ${i + 1}`} onClick={() => set({ cases: cases.filter((_, j) => j !== i) })}><IconTrash /></Button></legend>
                <div><div className="text-[13px] font-medium">When {sf.name} is</div><div className="flex flex-wrap gap-x-4">
                  {(sf.enum ?? []).map((v) => <Checkbox key={v} label={v} checked={(c.in ?? []).includes(v)} onChange={(e) => setCase(i, { in: toggle(c.in, v, e.target.checked) })} />)}
                </div></div>
                <div><div className="text-[13px] font-medium">these must be filled</div><div className="flex flex-wrap gap-x-4">
                  {others.map((f) => <Checkbox key={f.name} label={f.name} checked={(c.required ?? []).includes(f.name)} onChange={(e) => setCase(i, { required: toggle(c.required, f.name, e.target.checked) })} />)}
                </div></div>
                <div><div className="text-[13px] font-medium">these must be empty</div><div className="flex flex-wrap gap-x-4">
                  {others.map((f) => <Checkbox key={f.name} label={f.name} checked={(c.empty ?? []).includes(f.name)} onChange={(e) => setCase(i, { empty: toggle(c.empty, f.name, e.target.checked) })} />)}
                </div></div>
                {enums.length > 0 && <div><div className="text-[13px] font-medium">these may only take some of their values (tick the allowed ones)</div>
                  {enums.map((f) => (
                    <div key={f.name} className="flex flex-wrap items-center gap-x-4"><span className="font-mono text-[13px]">{f.name}</span>
                      {(f.enum ?? []).map((v) => <Checkbox key={v} label={v} checked={(c.allowed?.[f.name] ?? []).includes(v)}
                        onChange={(e) => { const cur = toggle(c.allowed?.[f.name], v, e.target.checked); const a = { ...(c.allowed ?? {}) }; if (cur.length) a[f.name] = cur; else delete a[f.name]; setCase(i, { allowed: a }); }} />)}
                    </div>))}
                </div>}
              </fieldset>
            ))}
            {sf && <div className="sm:col-span-2"><Button size="sm" onClick={() => set({ cases: [...cases, { in: [], required: [] }] })}><IconPlus /> Add case</Button></div>}
          </>;
        })()}

        <Input className="sm:col-span-2" label="Description" hint="Left blank, a sentence is written from the settings." value={r.description ?? ''} onChange={(e) => set({ description: e.target.value })} />
      </div>
      {problem && <p role="alert" className="mt-3 rounded-md bg-bad-bg px-3 py-2 text-[13px] text-bad">{problem}</p>}
    </Dialog>
  );
}

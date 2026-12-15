import { useState } from 'react';
import { useRowCap } from '@/components/useRowCap';
import { PanelCard } from '@/app/StepFrame';
import { Badge, Button, Dialog, Input, Select } from '@/components/ui';
import { IconPlus, IconTrash } from '@/components/icons';
import type { DistributionRule } from '@/lib/api';
import { DIST_LABEL, describeDistribution, distributionProblem, freshRule, isNumeric, kindsFor, optionsOf, resolveKey, targets, type DistKind } from '@/lib/distributions';
import type { CanonicalSchema } from '@/lib/types';

const num = (v: string): number | undefined => (v.trim() === '' || Number.isNaN(Number(v)) ? undefined : Number(v));
const VISIBLE = 5;
const show = (v: unknown) => (v === undefined || v === null ? '' : String(v));

/** Per-field value distributions (requirement 5): uniform, normal, weighted, sequential and skewed. */
export function DistributionsPanel({ schema, value, onChange }: { schema: CanonicalSchema; value: DistributionRule[]; onChange: (v: DistributionRule[]) => void }) {
  const [editing, setEditing] = useState<{ replace?: string; rule: DistributionRule } | null>(null);
  const rows = useRowCap(value.length, VISIBLE);
  const free = targets(schema).filter((t) => kindsFor(t.field).length > 0 && !value.some((d) => resolveKey(schema, d.key)?.key === t.key));
  const add = () => { const t = free[0]; if (t) setEditing({ rule: freshRule(t, kindsFor(t.field)[0]!) }); };
  return (
    <PanelCard title={`Distributions${value.length ? ` (${value.length})` : ''}`} aside={<Button size="sm" onClick={add} disabled={free.length === 0} title={free.length ? undefined : 'Every field that can take a distribution has one'}><IconPlus /> Add distribution</Button>}>
      {value.length === 0 ? (
        <p className="text-sm text-muted">No distributions: every field is spread evenly over its own range. Add one to shape a field, for example most orders in one status, or amounts around an average.</p>
      ) : (
        <>
        <div ref={rows.box} style={rows.boxProps.style} className={rows.boxProps.className}>
        <ul className="divide-y divide-line border-y border-line text-[13px]">
          {value.map((d) => {
            const problem = distributionProblem(d, schema);
            return (
              <li key={d.key} data-row className="grid grid-cols-[minmax(0,1fr)_auto] items-center gap-x-3 gap-y-0.5 py-1.5 sm:grid-cols-[minmax(0,15rem)_6.5rem_minmax(0,1fr)_auto]">
                <span className="truncate font-mono text-[12.5px]" title={d.key}>{d.key}</span>
                <span><Badge>{d.type}</Badge></span>
                <span className="col-span-2 min-w-0 text-muted sm:col-span-1 sm:truncate" title={describeDistribution(d)}>{describeDistribution(d)}{problem && <span role="alert" className="ml-1 text-bad">▲ {problem}</span>}</span>
                <span className="col-start-2 row-start-1 flex justify-end whitespace-nowrap sm:col-start-auto sm:row-start-auto">
                  {d.type !== 'optional_parent' && <Button size="sm" variant="ghost" aria-label={`Edit distribution ${d.key}`} onClick={() => setEditing({ replace: d.key, rule: d })}>Edit</Button>}
                  <Button size="sm" variant="ghost" aria-label={`Remove distribution ${d.key}`} onClick={() => onChange(value.filter((x) => x.key !== d.key))}><IconTrash /></Button>
                </span>
              </li>
            );
          })}
        </ul>
        </div>
        {rows.capped && <p className="mt-2 text-right text-xs font-medium text-muted">Showing {VISIBLE} of {value.length} · scroll for more</p>}
        </>
      )}
      {editing && (
        <DistributionEditor key={editing.replace ?? 'new'} schema={schema} initial={editing.rule} isNew={!editing.replace}
          freeKeys={new Set(free.map((t) => t.key).concat(editing.replace ? [resolveKey(schema, editing.replace)?.key ?? editing.replace] : []))}
          onClose={() => setEditing(null)}
          onSave={(rule) => { onChange(editing.replace ? value.map((d) => (d.key === editing.replace ? rule : d)) : [...value, rule]); setEditing(null); }} />
      )}
    </PanelCard>
  );
}

function DistributionEditor({ schema, initial, isNew, freeKeys, onSave, onClose }: { schema: CanonicalSchema; initial: DistributionRule; isNew: boolean; freeKeys: Set<string>; onSave: (r: DistributionRule) => void; onClose: () => void }) {
  const [r, setR] = useState<DistributionRule>(initial);
  const choices = targets(schema).filter((t) => kindsFor(t.field).length > 0 && freeKeys.has(t.key));
  const target = resolveKey(schema, r.key);
  const kinds = target ? kindsFor(target.field) : [];
  const f = target?.field;
  const set = (patch: Partial<DistributionRule>) => setR((x) => ({ ...x, ...patch }));
  const clear = (...keys: string[]) => setR((x) => { const c = { ...x }; for (const k of keys) delete c[k]; return c; });
  const problem = distributionProblem(r, schema);
  const date = f?.type === 'date';
  const timestamp = f?.type === 'timestamp';
  const weights = r.weights ?? {};
  const options = f ? [...optionsOf(f), ...(optionsOf(f).length && !f.required ? [''] : [])] : [];   // an optional field may also be left blank
  const nextValue = () => { let n = f && isNumeric(f) && typeof f.min === 'number' ? Math.ceil(f.min) : 1; while (Object.keys(weights).includes(String(n))) n++; return String(n); };
  const setWeight = (k: string, v: number | undefined) => { const w = { ...weights }; if (v === undefined) delete w[k]; else w[k] = v; set({ weights: w }); };

  return (
    <Dialog wide open onClose={onClose} title={isNew ? 'New distribution' : `Edit distribution ${initial.key}`}
      footer={<><Button onClick={onClose}>Cancel</Button><Button variant="primary" disabled={!!problem} onClick={() => onSave(r)}>Save distribution</Button></>}>
      <div className="grid gap-3 sm:grid-cols-2">
        <Select label="Field" value={target?.key ?? r.key} disabled={!isNew}
          onChange={(e) => { const t = choices.find((c) => c.key === e.target.value)!; setR(freshRule(t, kindsFor(t.field)[0]!)); }}>
          {(target && !choices.some((c) => c.key === target.key) ? [target] : []).concat(choices).map((t) => <option key={t.key} value={t.key}>{t.key} ({t.field.type})</option>)}
        </Select>
        <Select label="Distribution" value={String(r.type)} onChange={(e) => target && setR(freshRule(target, e.target.value as DistKind))}>
          {kinds.map((k) => <option key={k} value={k}>{DIST_LABEL[k]}</option>)}
        </Select>

        {r.type === 'weighted' && (
          <fieldset className="rounded-md border border-line p-2 sm:col-span-2">
            <legend className="px-1 text-[13px] font-medium">Odds: a bigger weight is picked more often (0 never)</legend>
            {options.length > 0 ? (
              <div className="grid gap-2 sm:grid-cols-3">
                {options.map((o) => <Input key={o} label={o || '(leave blank)'} type="number" min={0} value={show(weights[o])} onChange={(e) => setWeight(o, num(e.target.value))} />)}
              </div>
            ) : (
              <>
                {Object.entries(weights).map(([k, w], i) => (
                  <div key={i} className="mb-2 grid grid-cols-[1fr_8rem_auto] items-end gap-2">
                    <Input label={`Value ${i + 1}`} value={k} onChange={(e) => { const next: Record<string, number> = {}; Object.entries(weights).forEach(([kk, vv], j) => { next[j === i ? e.target.value : kk] = vv; }); set({ weights: next }); }} />
                    <Input label="Weight" type="number" min={0} value={show(w)} onChange={(e) => setWeight(k, num(e.target.value) ?? 0)} />
                    <Button size="sm" variant="ghost" aria-label={`Remove value ${k}`} onClick={() => setWeight(k, undefined)}><IconTrash /></Button>
                  </div>
                ))}
                <Button size="sm" onClick={() => setWeight(nextValue(), 1)}><IconPlus /> Add value</Button>
              </>
            )}
          </fieldset>
        )}

        {r.type === 'normal' && <>
          <Input label="Mean (the middle)" type="number" value={show(r.mean)} onChange={(e) => set({ mean: num(e.target.value) })} />
          <Input label="Standard deviation (the spread)" type="number" min={0} value={show(r.stddev)} onChange={(e) => set({ stddev: num(e.target.value) })} />
          <Input label="Lowest allowed (optional)" type="number" value={show(r.min)} onChange={(e) => (num(e.target.value) === undefined ? clear('min') : set({ min: num(e.target.value) }))} />
          <Input label="Highest allowed (optional)" type="number" value={show(r.max)} onChange={(e) => (num(e.target.value) === undefined ? clear('max') : set({ max: num(e.target.value) }))} />
        </>}

        {r.type === 'sequential' && <>
          <Input label="Start at" type="number" value={show(r.start)} onChange={(e) => set({ start: num(e.target.value) })} />
          <Input label="Step between rows" type="number" value={show(r.step)} onChange={(e) => (num(e.target.value) === undefined ? clear('step') : set({ step: num(e.target.value) }))} />
        </>}

        {r.type === 'skewed' && <>
          <Input label="Smallest value" type="number" value={show(r.min)} onChange={(e) => set({ min: num(e.target.value) })} />
          <Input label="Largest value" type="number" value={show(r.max)} onChange={(e) => set({ max: num(e.target.value) })} />
          <Input className="sm:col-span-2" label="Decay" type="number" step="0.05" min={0} value={show(r.decay)} hint="Each value is this much as likely as the one before. 0.9 strongly favours small values; 1 is flat." onChange={(e) => set({ decay: num(e.target.value) })} />
        </>}

        {r.type === 'uniform' && !timestamp && <>
          <Input label={date ? 'Earliest (YYYY-MM-DD, optional)' : 'Lowest (optional)'} type={date ? 'date' : 'number'} value={show(r.min)}
            onChange={(e) => { const v = date ? e.target.value : num(e.target.value); v === undefined || v === '' ? clear('min') : set({ min: v }); }} />
          <Input label={date ? 'Latest (YYYY-MM-DD, optional)' : 'Highest (optional)'} type={date ? 'date' : 'number'} value={show(r.max)}
            onChange={(e) => { const v = date ? e.target.value : num(e.target.value); v === undefined || v === '' ? clear('max') : set({ max: v }); }} />
        </>}
        {r.type === 'uniform' && timestamp && <>
          <Input label="From (UTC timestamp)" value={show(r.start)} placeholder="2026-01-01T00:00:00Z" onChange={(e) => set({ start: e.target.value })} />
          <Input label="To (UTC timestamp)" value={show(r.end)} placeholder="2026-12-31T23:59:59Z" onChange={(e) => set({ end: e.target.value })} />
          <Input label="Step (minutes)" type="number" min={1} value={show(r.step_minutes)} onChange={(e) => set({ step_minutes: num(e.target.value) })} />
        </>}
      </div>
      {problem && <p role="alert" className="mt-3 rounded-md bg-bad-bg px-3 py-2 text-[13px] text-bad">{problem}</p>}
    </Dialog>
  );
}

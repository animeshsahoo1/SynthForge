import { useMemo } from 'react';
import { useQuery } from '@tanstack/react-query';
import { StepFrame, PanelCard } from '@/app/StepFrame';
import { Badge, Button, Checkbox, Input, Select, Skeleton } from '@/components/ui';
import { ErrorState } from '@/components/feedback';
import { IconPlus, IconTrash } from '@/components/icons';
import { ClassGlyph } from '@/components/icons';
import { api, type DefectRule, type Scenario } from '@/lib/api';
import { classOfDefect, preflight, resolveBudget, MIX_KEY, type MixClass } from '@/lib/budget';
import { validateScenario } from '@/lib/validation';
import { useDraft } from '@/state/draft';
import { useEnsureScenario } from '@/state/useScenario';

const FORMATS = [
  { id: 'csv', label: 'CSV', required: true }, { id: 'json', label: 'JSON', required: true }, { id: 'jsonl', label: 'JSONL', required: true }, { id: 'sql_insert', label: 'SQL INSERT', required: true },
  { id: 'xml', label: 'XML' }, { id: 'xlsx', label: 'XLSX' }, { id: 'parquet', label: 'Parquet' },
];
const CLS: { id: MixClass; label: string; key: 'badPct' | 'anomalyPct' | 'boundaryPct' }[] = [
  { id: 'bad', label: 'Bad (must fail)', key: 'badPct' }, { id: 'anomaly', label: 'Anomaly (valid, flagged)', key: 'anomalyPct' }, { id: 'boundary_valid', label: 'Boundary (valid, must pass)', key: 'boundaryPct' },
];
const num = (v: string) => (v.trim() === '' ? NaN : Number(v));
const show = (n: number) => (Number.isNaN(n) ? '' : String(n));

export function ScenarioPage() {
  const { draft, dispatch } = useDraft();
  const { scenario, isLoading, error, retry } = useEnsureScenario();
  const schema = draft.schema!;
  const catalogQ = useQuery({ queryKey: ['catalog'], queryFn: () => api.getCatalog() });
  const profilesQ = useQuery({ queryKey: ['profiles'], queryFn: () => api.getProfiles() });
  const catalog = catalogQ.data;
  const issues = useMemo(() => validateScenario(scenario, schema), [scenario, schema]);
  const warnings = useMemo(() => (scenario ? preflight(scenario, catalog, schema.entities) : []), [scenario, catalog, schema]);
  const budget = useMemo(() => (scenario ? resolveBudget(scenario, catalog) : []), [scenario, catalog]);
  const errors = [...issues.map((i) => i.message), ...warnings.filter((w) => w.severity === 'error').map((w) => w.text)];
  const set = (patch: Partial<Scenario>) => scenario && dispatch({ type: 'setScenario', scenario: { ...scenario, ...patch } });
  const setMix = (entity: string, key: 'badPct' | 'anomalyPct' | 'boundaryPct', v: number | undefined) => {
    if (!scenario) return;
    const em = { ...(scenario.entityMix ?? {}) };
    const cur = { ...(em[entity] ?? {}) };
    if (v === undefined || Number.isNaN(v)) delete cur[key]; else cur[key] = v;
    if (Object.keys(cur).length) em[entity] = cur; else delete em[entity];
    set({ entityMix: em });
  };
  const setRule = (id: string, patch: Partial<DefectRule>) => scenario && set({ defects: scenario.defects.map((d) => (d.id === id ? { ...d, ...patch } : d)) });
  const addRule = () => {
    if (!scenario || !catalog) return;
    let n = scenario.defects.length + 1;
    while (scenario.defects.some((d) => d.id === `X${String(n).padStart(2, '0')}`)) n++;
    set({ defects: [...scenario.defects, { id: `X${String(n).padStart(2, '0')}`, defectId: catalog.defects[0]!.defect_id, entity: schema.entities[0]!.name }] });
  };

  return (
    <StepFrame id="scenario" nextLabel="Continue to Defect Preview" proceed={{ ok: !!scenario && errors.length === 0, reasons: !scenario ? ['Loading the default scenario.'] : errors.slice(0, 3) }}>
      {(isLoading || (!scenario && !error)) && <div aria-busy="true" className="space-y-2"><Skeleton className="h-24" label="Loading scenario" /><Skeleton className="h-64" /></div>}
      {error && <ErrorState error={error} onRetry={retry} />}
      {scenario && (
        <div className="grid grid-cols-[minmax(0,1fr)] gap-4 lg:grid-cols-[minmax(0,1fr)_22rem]">
          <div className="min-w-0 space-y-4">
            <PanelCard title="Profile">
              {profilesQ.isPending && <Skeleton className="h-16" label="Loading profiles" />}
              {profilesQ.isError && <ErrorState error={profilesQ.error} onRetry={() => profilesQ.refetch()} />}
              <div role="radiogroup" aria-label="Profile" className="grid gap-2 sm:grid-cols-2 xl:grid-cols-3">
                {(profilesQ.data ?? []).map((p) => {
                  const mix = p.quality_mix ?? {};
                  const pct = (v: unknown) => (typeof v === 'string' ? Number(v.replace('%', '')) : Number(v ?? 0));
                  const on = scenario.profileId === p.profile_id;
                  return (
                    <button key={p.profile_id} role="radio" aria-checked={on} onClick={() => set({ profileId: p.profile_id, badPct: pct(mix.bad_pct), anomalyPct: pct(mix.anomaly_pct), boundaryPct: pct(mix.boundary_valid_pct) })}
                      className={`rounded-md border p-2 text-left text-sm ${on ? 'border-brand bg-surface-2' : 'border-line hover:bg-surface-2'}`}>
                      <span className="font-medium">{p.title ?? p.profile_id}</span>
                      <span className="mt-0.5 block text-xs text-muted">bad {pct(mix.bad_pct)}% · anomaly {pct(mix.anomaly_pct)}% · boundary {pct(mix.boundary_valid_pct)}%</span>
                    </button>
                  );
                })}
              </div>
              <p className="mt-2 text-xs text-muted">Choosing a profile sets only the dataset percentages. Your defect rules, entity overrides, volumes and seed are kept.</p>
            </PanelCard>

            <PanelCard title="Volume, seed and dates">
              <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
                {schema.entities.map((e) => <Input key={e.name} label={`Rows: ${e.name}`} type="number" min={1} value={show(scenario.volume[e.name] ?? NaN)} error={issues.find((i) => i.path === `volume.${e.name}`)?.message} onChange={(ev) => set({ volume: { ...scenario.volume, [e.name]: num(ev.target.value) } })} />)}
              </div>
              <div className="mt-3 grid gap-3 sm:grid-cols-3">
                <Input label="Seed" hint="Same seed and config give identical output." value={scenario.seed} error={issues.find((i) => i.path === 'seed')?.message} onChange={(ev) => set({ seed: ev.target.value })} />
                <Input label="Date from" type="date" value={scenario.dateFrom} onChange={(ev) => set({ dateFrom: ev.target.value })} />
                <Input label="Date to" type="date" value={scenario.dateTo} error={issues.find((i) => i.path === 'dates')?.message} onChange={(ev) => set({ dateTo: ev.target.value })} />
              </div>
            </PanelCard>

            <PanelCard title="Quality mix">
              <div className="grid gap-3 sm:grid-cols-3">
                {CLS.map((c) => <Input key={c.id} label={`${c.label} %`} type="number" min={0} max={100} step="0.5" value={show(scenario[c.key])} error={issues.find((i) => i.path === c.key)?.message} onChange={(ev) => set({ [c.key]: num(ev.target.value) } as Partial<Scenario>)} />)}
              </div>
              {issues.find((i) => i.path === 'mix') && <p role="alert" className="mt-2 text-[13px] text-bad">{issues.find((i) => i.path === 'mix')!.message}</p>}
              <details className="mt-3">
                <summary className="cursor-pointer text-sm font-medium">Per-entity overrides</summary>
                <p className="mb-2 mt-1 text-xs text-muted">Precedence: rule, then entity, then dataset, then profile. Leave blank to inherit the dataset value.</p>
                <div className="overflow-x-auto">
                  <table className="w-full min-w-[32rem] text-sm">
                    <caption className="sr-only">Per-entity mix overrides</caption>
                    <thead className="text-left text-xs uppercase text-muted"><tr><th className="py-1">Entity</th>{CLS.map((c) => <th key={c.id}>{c.id === 'boundary_valid' ? 'Boundary' : c.id === 'bad' ? 'Bad' : 'Anomaly'} %</th>)}</tr></thead>
                    <tbody>{schema.entities.map((e) => (
                      <tr key={e.name} className="border-t border-line/60"><th scope="row" className="py-1 text-left font-mono font-normal">{e.name}</th>
                        {CLS.map((c) => <td key={c.id} className="pr-2"><input aria-label={`${e.name} ${c.id} override`} type="number" min={0} max={100} placeholder={String(scenario[c.key])} className="h-8 w-20 rounded border border-line bg-surface px-2" value={show(scenario.entityMix?.[e.name]?.[MIX_KEY[c.id]] ?? NaN)} onChange={(ev) => setMix(e.name, c.key, num(ev.target.value))} /></td>)}
                      </tr>))}</tbody>
                  </table>
                </div>
              </details>
            </PanelCard>

            <PanelCard title="Defect rules" aside={<Button size="sm" onClick={addRule} disabled={!catalog}><IconPlus /> Add rule</Button>}>
              {catalogQ.isPending && <Skeleton className="h-16" label="Loading defect catalog" />}
              {catalogQ.isError && <ErrorState error={catalogQ.error} onRetry={() => catalogQ.refetch()} />}
              {catalog && scenario.defects.length === 0 && <p className="text-sm text-muted">No defect rules. Add one to plant defects; percentages above only set the budget.</p>}
              <ul className="space-y-2">
                {catalog && scenario.defects.map((d) => {
                  const cls = classOfDefect(catalog, d.defectId);
                  const ent = schema.entities.find((e) => e.name === d.entity);
                  return (
                    <li key={d.id} className="grid grid-cols-2 gap-x-3 gap-y-2 rounded-lg border border-line p-3 sm:grid-cols-12 sm:items-end">
                      <span className="col-span-2 flex items-center gap-1 pb-2 font-mono text-xs sm:col-span-2"><ClassGlyph cls={cls} size={12} />{d.id}</span>
                      <Select className="col-span-2 sm:col-span-9" label="Defect" value={d.defectId} onChange={(ev) => setRule(d.id, { defectId: ev.target.value })}>{catalog.defects.map((x) => <option key={x.defect_id} value={x.defect_id}>{x.name} ({x.class})</option>)}</Select>
                      <Select className="sm:col-span-4" label="Entity" value={d.entity} onChange={(ev) => setRule(d.id, { entity: ev.target.value, field: undefined })}>{schema.entities.map((e) => <option key={e.name}>{e.name}</option>)}</Select>
                      <Select className="sm:col-span-4" label="Field" value={d.field ?? ''} onChange={(ev) => setRule(d.id, { field: ev.target.value || undefined })}><option value="">(any)</option>{ent?.fields.map((f) => <option key={f.name}>{f.name}</option>)}</Select>
                      <Input className="sm:col-span-2" label="Count" type="number" min={0} value={show(d.count ?? NaN)} onChange={(ev) => { const v = num(ev.target.value); setRule(d.id, { count: Number.isNaN(v) ? undefined : v }); }} />
                      <Input className="sm:col-span-2" label="% rows" type="number" min={0} max={100} value={show(d.pct ?? NaN)} onChange={(ev) => { const v = num(ev.target.value); setRule(d.id, { pct: Number.isNaN(v) ? undefined : v }); }} />
                      <Button className="col-span-2 sm:order-none sm:col-span-1 sm:col-start-12 sm:row-start-1 sm:justify-self-end" size="sm" variant="ghost" aria-label={`Remove rule ${d.id}`} onClick={() => set({ defects: scenario.defects.filter((x) => x.id !== d.id) })}><IconTrash /></Button>
                    </li>
                  );
                })}
              </ul>
            </PanelCard>

            <PanelCard title="Output formats">
              <div className="flex flex-wrap gap-x-5">
                {FORMATS.map((f) => <Checkbox key={f.id} label={f.label} checked={scenario.formats.includes(f.id)} onChange={(ev) => set({ formats: ev.target.checked ? [...scenario.formats, f.id] : scenario.formats.filter((x) => x !== f.id) })} />)}
              </div>
              {issues.find((i) => i.path === 'formats') && <p role="alert" className="text-[13px] text-bad">{issues.find((i) => i.path === 'formats')!.message}</p>}
            </PanelCard>
          </div>

          <aside className="space-y-4 lg:sticky lg:top-4 lg:self-start" aria-label="Budget and pre-flight">
            <PanelCard title="Budget">
              <p className="mb-2 text-xs text-muted">rows × percent, rounded half up</p>
              {budget.length === 0 ? <p className="text-sm text-muted">Nothing will be planted.</p> : (
                <table className="w-full table-fixed text-xs"><caption className="sr-only">Planned deliberate rows per entity and class</caption>
                  <colgroup><col className="w-[30%]" /><col className="w-[22%]" /><col /><col className="w-10" /></colgroup>
                  <thead className="text-left uppercase text-muted"><tr><th className="pb-1 pr-2 font-medium">Entity</th><th className="pb-1 pr-2 font-medium">Class</th><th className="pb-1 pr-2 font-medium">Math</th><th className="pb-1 text-right font-medium">Rows</th></tr></thead>
                  <tbody>{budget.map((l) => (
                    <tr key={`${l.entity}-${l.cls}`} className="border-t border-line/60 align-top"><td className="break-words py-1.5 pr-2 font-mono">{l.entity}</td><td className="py-1.5 pr-2"><span className="inline-flex items-center gap-1"><ClassGlyph cls={l.cls} size={10} />{l.cls === 'boundary_valid' ? 'boundary' : l.cls}</span></td><td className="break-words py-1.5 pr-2">{l.formula}{l.level === 'entity' && <Badge className="ml-1" tone="info">entity</Badge>}</td><td className="py-1.5 text-right font-semibold">{l.planned}</td></tr>
                  ))}</tbody>
                </table>
              )}
            </PanelCard>
            <PanelCard title="Pre-flight">
              {warnings.length === 0 && errors.length === 0 ? <p className="text-sm text-ok">No problems found.</p> : (
                <ul className="space-y-1.5 text-[13px]">
                  {warnings.map((w) => <li key={w.id} className={w.severity === 'error' ? 'text-bad' : 'text-warn'}><strong>{w.severity === 'error' ? 'Blocking: ' : 'Heads-up: '}</strong>{w.text}</li>)}
                  {issues.map((i) => <li key={i.path + i.message} className="text-bad"><strong>Blocking: </strong>{i.message}</li>)}
                </ul>
              )}
            </PanelCard>
          </aside>
        </div>
      )}
    </StepFrame>
  );
}

import { useMemo } from 'react';
import { useQuery } from '@tanstack/react-query';
import { StepFrame, PanelCard } from '@/app/StepFrame';
import { Badge, Button, Input, Skeleton } from '@/components/ui';
import { ErrorState } from '@/components/feedback';
import { ClassGlyph } from '@/components/icons';
import { api, type DefectRule, type Scenario } from '@/lib/api';
import { preflight, resolveBudget, MIX_KEY, type MixClass } from '@/lib/budget';
import { validateScenario } from '@/lib/validation';
import { DistributionsPanel } from './DistributionsPanel';
import { WebFormPanel } from './WebFormPanel';
import { SaveBar } from '@/features/configs/SaveBar';
import { useDraft } from '@/state/draft';
import { useEnsureScenario } from '@/state/useScenario';
import { capacityWarnings } from '@/lib/capacity';
import { defectsFor } from '@/lib/defectCompat';
import { DefectRules } from './DefectRules';

const FORMATS = [
  { id: 'csv', label: 'CSV', required: true }, { id: 'json', label: 'JSON', required: true }, { id: 'jsonl', label: 'JSONL', required: true }, { id: 'sql_insert', label: 'SQL INSERT', required: true },
  { id: 'xml', label: 'XML' }, { id: 'xlsx', label: 'XLSX' },
];
const CLS: { id: MixClass; label: string; key: 'badPct' | 'anomalyPct' | 'boundaryPct' }[] = [
  { id: 'bad', label: 'Bad (must fail)', key: 'badPct' }, { id: 'anomaly', label: 'Anomaly (valid, flagged)', key: 'anomalyPct' }, { id: 'boundary_valid', label: 'Boundary (valid, must pass)', key: 'boundaryPct' },
];
const pctText = (n: number) => (Number.isFinite(n) ? `${n}%` : 'set below');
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
  const budget = useMemo(() => (scenario ? resolveBudget(scenario, catalog) : []), [scenario, catalog]);
  const capacity = useMemo(() => capacityWarnings(budget, catalog, draft.mode ?? undefined, schema), [budget, catalog, draft.mode, schema]);
  const warnings = useMemo(() => (scenario ? [...preflight(scenario, catalog, schema.entities), ...capacity] : []), [scenario, catalog, schema, capacity]);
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
  const nextRuleId = () => {
    let n = (scenario?.defects.length ?? 0) + 1;
    while (scenario?.defects.some((d) => d.id === `X${String(n).padStart(2, '0')}`)) n++;
    return `X${String(n).padStart(2, '0')}`;
  };
  const addRule = () => {
    if (!scenario || !catalog) return;
    set({ defects: [...scenario.defects, { id: nextRuleId(), defectId: (defectsFor(catalog, draft.mode ?? undefined, schema, schema.entities[0]!.name)[0] ?? catalog.defects[0]!).defect_id, entity: schema.entities[0]!.name }] });
  };
  /** From the catalog drawer: a rule for this defect on the first entity it fits (this mode first, then any). */
  const addRuleFor = (defectId: string): string | null => {
    if (!scenario || !catalog) return null;
    const fitsOn = (mode: typeof draft.mode | undefined) => schema.entities.find((e) => defectsFor(catalog, mode ?? undefined, schema, e.name).some((x) => x.defect_id === defectId));
    const entity = fitsOn(draft.mode) ?? fitsOn(undefined);
    if (!entity) return null;
    const id = nextRuleId();
    set({ defects: [...scenario.defects, { id, defectId, entity: entity.name }] });
    return id;
  };

  return (
    <StepFrame id="scenario" nextLabel="Continue to Defect Preview" proceed={{ ok: !!scenario && errors.length === 0, reasons: !scenario ? ['Loading the default scenario.'] : errors.slice(0, 3) }}>
      {(isLoading || (!scenario && !error)) && <div aria-busy="true" className="space-y-2"><Skeleton className="h-24" label="Loading scenario" /><Skeleton className="h-64" /></div>}
      {error && <ErrorState error={error} onRetry={retry} />}
      {scenario && (
        <div className="grid grid-cols-[minmax(0,1fr)] gap-4 lg:grid-cols-[minmax(0,1fr)_19rem]">
          <div className="min-w-0 space-y-7">
            <Group n={1} title="Shape the data">
            <PanelCard title="Profile" aside={<span className="text-xs text-muted">Sets the dataset percentages only</span>}>
              {profilesQ.isPending && <Skeleton className="h-16" label="Loading profiles" />}
              {profilesQ.isError && <ErrorState error={profilesQ.error} onRetry={() => profilesQ.refetch()} />}
              <div role="radiogroup" aria-label="Profile" className="grid gap-2 sm:grid-cols-2 xl:grid-cols-3">
                {(profilesQ.data ?? []).map((p) => {
                  const mix = p.quality_mix ?? {};
                  const pct = (v: unknown) => (typeof v === 'string' ? Number(v.replace('%', '')) : Number(v ?? 0));
                  const on = scenario.profileId === p.profile_id;
                  const parts = [['bad', pct(mix.bad_pct)], ['anomaly', pct(mix.anomaly_pct)], ['boundary_valid', pct(mix.boundary_valid_pct)]] as const;
                  return (
                    <button key={p.profile_id} type="button" role="radio" aria-checked={on} onClick={() => set({ profileId: p.profile_id, badPct: pct(mix.bad_pct) || 0, anomalyPct: pct(mix.anomaly_pct) || 0, boundaryPct: pct(mix.boundary_valid_pct) || 0 })}
                      className={`sf-btn group flex items-center gap-3 rounded-xl px-3 py-2.5 text-left ${on ? 'bg-primary text-primary-ink shadow-[0_10px_24px_-14px_rgb(20_15_40/.6)]' : 'bg-surface-2 shadow-[inset_0_0_0_1px_var(--line)] hover:bg-surface-3'}`}>
                      <span aria-hidden className={`grid size-4 flex-none place-items-center rounded-full border ${on ? 'border-brand bg-brand' : 'border-line-strong bg-surface'}`}><span className={`size-1.5 rounded-full bg-primary-ink transition-transform duration-150 ${on ? 'scale-100' : 'scale-0'}`} /></span>
                      <span className="min-w-0 flex-1">
                        <span className="block truncate text-[13.5px] font-medium">{p.title ?? p.profile_id}</span>
                        <span aria-hidden className={`mt-0.5 flex gap-2.5 font-mono text-[11px] ${on ? 'text-primary-ink/70' : 'text-muted'}`}>
                          {parts.map(([c, v]) => <span key={c} className="inline-flex items-center gap-1"><ClassGlyph cls={c} size={8} />{Number.isFinite(v) ? `${v}%` : 'set'}</span>)}
                        </span>
                        <span className="sr-only">: bad {pctText(pct(mix.bad_pct))}, anomaly {pctText(pct(mix.anomaly_pct))}, boundary {pctText(pct(mix.boundary_valid_pct))}</span>
                      </span>
                    </button>
                  );
                })}
              </div>
              <p className="mt-3 text-xs text-muted">Choosing a profile sets only the dataset percentages. Your defect rules, entity overrides, volumes and seed are kept.</p>
            </PanelCard>

            <PanelCard title="Volume, seed and dates">
              <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
                {schema.entities.map((e) => <Input key={e.name} label={`Rows: ${e.name}`} type="number" min={1} value={show(scenario.volume[e.name] ?? NaN)} error={issues.find((i) => i.path === `volume.${e.name}`)?.message} onChange={(ev) => set({ volume: { ...scenario.volume, [e.name]: num(ev.target.value) } })} />)}
              </div>
              <div className="mt-4 grid gap-3 border-t border-line pt-4 sm:grid-cols-3">
                <Input label="Seed" hint="Same seed and config give identical output." value={scenario.seed} error={issues.find((i) => i.path === 'seed')?.message} onChange={(ev) => set({ seed: ev.target.value })} />
                <Input label="Date from" type="date" value={scenario.dateFrom} onChange={(ev) => set({ dateFrom: ev.target.value })} />
                <Input label="Date to" type="date" value={scenario.dateTo} error={issues.find((i) => i.path === 'dates')?.message} onChange={(ev) => set({ dateTo: ev.target.value })} />
              </div>
            </PanelCard>

            <DistributionsPanel schema={schema} value={scenario.distributions ?? []} onChange={(v) => set({ distributions: v })} />
            </Group>

            <Group n={2} title="Plant defects">
            <PanelCard title="Quality mix" aside={<span className="text-xs text-muted">Percent of each entity's rows</span>}>
              <div className="grid gap-3 sm:grid-cols-3">
                {CLS.map((c) => <Input key={c.id} label={`${c.label} %`} type="number" min={0} max={100} step="0.5" value={show(scenario[c.key])} error={issues.find((i) => i.path === c.key)?.message} onChange={(ev) => set({ [c.key]: num(ev.target.value) } as Partial<Scenario>)} />)}
              </div>
              {issues.find((i) => i.path === 'mix') && <p role="alert" className="mt-2 text-[13px] text-bad">{issues.find((i) => i.path === 'mix')!.message}</p>}
              <Overrides scenario={scenario} entities={schema.entities.map((e) => e.name)} setMix={setMix} clear={() => set({ entityMix: {} })} />
            </PanelCard>

            <DefectRules catalog={catalog} pending={catalogQ.isPending} error={catalogQ.isError ? catalogQ.error : undefined} onRetry={() => catalogQ.refetch()}
              scenario={scenario} schema={schema} mode={draft.mode ?? undefined} set={set} setRule={setRule} addRule={addRule} addRuleFor={addRuleFor} />

            {draft.mode === 'form' && <WebFormPanel scenario={scenario} onChange={set} />}
            </Group>

            <Group n={3} title="Output and save">
            <div className="grid items-start gap-4 xl:grid-cols-[minmax(0,1fr)_minmax(0,1.6fr)]">
              <PanelCard title="Output formats">
                <div role="group" aria-label="Output formats" className="flex flex-wrap gap-2">
                  {FORMATS.map((f) => {
                    const on = scenario.formats.includes(f.id);
                    return (
                      <label key={f.id} className={`sf-btn inline-flex min-h-8 cursor-pointer items-center gap-2 rounded-full px-3 text-[13px] font-medium shadow-[inset_0_0_0_1px_var(--line)] ${on ? 'bg-brand-soft text-ink shadow-[inset_0_0_0_1px_color-mix(in_srgb,var(--brand)_45%,transparent)]' : 'bg-surface-2 text-muted hover:text-ink'}`}>
                        <input type="checkbox" className="size-3.5 accent-[var(--brand)]" checked={on} onChange={(ev) => set({ formats: ev.target.checked ? [...scenario.formats, f.id] : scenario.formats.filter((x) => x !== f.id) })} />
                        {f.label}
                      </label>
                    );
                  })}
                </div>
                {issues.find((i) => i.path === 'formats') && <p role="alert" className="mt-2 text-[13px] text-bad">{issues.find((i) => i.path === 'formats')!.message}</p>}
              </PanelCard>
              <SaveBar blocked={errors.length > 0} />
            </div>
            </Group>
          </div>

          <aside className="space-y-4 lg:sticky lg:top-4 lg:self-start" aria-label="Budget and pre-flight">
            <PanelCard title="Budget">
              <BudgetTable budget={budget} />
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

/** Planned deliberate rows, grouped by entity: one line per class, the formula beside it, the rounded rows on the right. */
function BudgetTable({ budget }: { budget: ReturnType<typeof resolveBudget> }) {
  if (budget.length === 0) return <p className="text-sm text-muted">Nothing will be planted.</p>;
  const groups = [...new Set(budget.map((l) => l.entity))].map((entity) => ({ entity, lines: budget.filter((l) => l.entity === entity) }));
  const total = budget.reduce((n, l) => n + l.planned, 0);
  const hasEntityLevel = budget.some((l) => l.level === 'entity');
  return (
    <>
      <table className="w-full text-[12.5px]">
        <caption className="sr-only">Planned deliberate rows per entity and class</caption>
        <thead className="sr-only"><tr><th>Class</th><th>Rows × percent</th><th>Planned rows</th></tr></thead>
        {groups.map((g, gi) => (
          <tbody key={g.entity} className={gi > 0 ? 'border-t border-line' : ''}>
            <tr>
              <th colSpan={3} scope="rowgroup" className={`pb-1 text-left font-normal ${gi > 0 ? 'pt-2.5' : ''}`}>
                <span className="flex items-baseline justify-between gap-2">
                  <span className="truncate font-mono text-[12px] font-medium text-ink" title={g.entity}>{g.entity}</span>
                  <span className="flex-none text-[11px] text-faint">{g.lines[0]!.rows.toLocaleString()} rows</span>
                </span>
              </th>
            </tr>
            {g.lines.map((l) => (
              <tr key={l.cls} className="[&>td]:py-[3px]">
                <td className="w-[5.5rem] whitespace-nowrap pr-2 text-muted"><span className="inline-flex items-center gap-1.5"><ClassGlyph cls={l.cls} size={9} />{l.cls === 'boundary_valid' ? 'boundary' : l.cls}</span></td>
                <td className="whitespace-nowrap pr-2 text-[11.5px] tabular-nums text-faint" title={l.formula}>
                  <span className={l.level === 'entity' ? 'text-info underline decoration-dotted underline-offset-2' : ''}>{l.pct}%</span> × {l.rows} = {Number(l.exact.toFixed(2))}
                  {l.level === 'entity' && <span className="sr-only"> (set for this entity)</span>}
                </td>
                <td className="w-8 text-right font-mono font-semibold tabular-nums text-ink" title={l.planned > l.budget ? 'A rule asks for more rows than the percentage' : undefined}>{l.planned}</td>
              </tr>
            ))}
          </tbody>
        ))}
        <tfoot className="border-t border-line-strong">
          <tr><td colSpan={2} className="pt-2 text-[12px] font-medium">Total planned</td><td className="pt-2 text-right font-mono font-semibold tabular-nums">{total}</td></tr>
        </tfoot>
      </table>
      <p className="mt-3 text-[11px] leading-snug text-faint">Rows × percent, rounded half up.{hasEntityLevel && <> <span className="text-info underline decoration-dotted underline-offset-2">Underlined</span> percentages are set for that entity.</>}</p>
    </>
  );
}

/** A numbered group of panels: what you are deciding, in order. */
function Group({ n, title, children }: { n: number; title: string; children: React.ReactNode }) {
  return (
    <div className="space-y-3">
      <p className="sf-eyebrow flex items-center gap-2 text-ink"><span aria-hidden className="grid size-5 place-items-center rounded-full bg-primary font-mono text-[10px] tracking-normal text-primary-ink">{n}</span>{title}</p>
      <div className="space-y-4">{children}</div>
    </div>
  );
}

/** Per-entity mix overrides: blank inherits the dataset percentage (shown as the placeholder). */
function Overrides({ scenario, entities, setMix, clear }: { scenario: Scenario; entities: string[]; setMix: (entity: string, key: 'badPct' | 'anomalyPct' | 'boundaryPct', v: number | undefined) => void; clear: () => void }) {
  const set = Object.values(scenario.entityMix ?? {}).reduce((n, m) => n + Object.keys(m ?? {}).length, 0);
  return (
    <details className="group mt-4 rounded-xl border border-line bg-surface-2/50 open:bg-surface">
      <summary className="flex cursor-pointer list-none items-center gap-2 px-3.5 py-2.5 text-[13px] font-medium [&::-webkit-details-marker]:hidden">
        <span aria-hidden className="text-faint transition-transform duration-150 group-open:rotate-90">›</span>
        Per-entity overrides
        {set > 0 ? <Badge tone="info">{set} set</Badge> : <span className="text-xs font-normal text-faint">none</span>}
      </summary>
      <div className="border-t border-line px-3.5 pb-3.5 pt-3">
        <div className="mb-2.5 flex flex-wrap items-center justify-between gap-2">
          <p className="text-xs text-muted">Precedence: rule, then entity, then dataset, then profile. Leave blank to inherit the dataset value.</p>
          {set > 0 && <Button size="sm" variant="ghost" onClick={clear}>Clear all</Button>}
        </div>
        <div className="overflow-x-auto">
          <table className="w-full min-w-[28rem] text-sm">
            <caption className="sr-only">Per-entity mix overrides</caption>
            <thead className="text-left text-xs text-muted"><tr><th className="pb-1.5 font-medium">Entity</th>{CLS.map((c) => <th key={c.id} className="pb-1.5 font-medium"><span className="inline-flex items-center gap-1.5"><ClassGlyph cls={c.id} size={9} />{c.id === 'boundary_valid' ? 'Boundary' : c.id === 'bad' ? 'Bad' : 'Anomaly'} %</span></th>)}</tr></thead>
            <tbody>{entities.map((e) => (
              <tr key={e} className="border-t border-line/70"><th scope="row" className="py-1.5 pr-3 text-left font-mono text-[12.5px] font-normal">{e}</th>
                {CLS.map((c) => {
                  const v = scenario.entityMix?.[e]?.[MIX_KEY[c.id]];
                  return <td key={c.id} className="py-1.5 pr-2"><input aria-label={`${e} ${c.id} override`} type="number" min={0} max={100} placeholder={String(scenario[c.key])}
                    className={`h-8 w-24 rounded-lg border bg-surface px-2.5 text-sm tabular-nums placeholder:text-faint hover:border-line-strong focus-visible:border-brand focus-visible:outline-none focus-visible:ring-3 focus-visible:ring-brand/20 ${v !== undefined ? 'border-info/50 text-info' : 'border-line'}`}
                    value={show(v ?? NaN)} onChange={(ev) => setMix(e, c.key, num(ev.target.value))} /></td>;
                })}
              </tr>))}</tbody>
          </table>
        </div>
      </div>
    </details>
  );
}

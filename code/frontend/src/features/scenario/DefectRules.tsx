import { useMemo, useState } from 'react';
import { useRowCap } from '@/components/useRowCap';
import { Badge, Button, Drawer, Input, Select, Skeleton, Tooltip, cx, useToast } from '@/components/ui';
import { ErrorState } from '@/components/feedback';
import { ClassGlyph, IconBook, IconInfo, IconPlus, IconSearch, IconTrash } from '@/components/icons';
import { PanelCard } from '@/app/StepFrame';
import type { DefectRule, Scenario } from '@/lib/api';
import type { CanonicalSchema, Catalog, DefectSpec } from '@/lib/types';
import { classOfDefect } from '@/lib/budget';
import { CLASS_LABEL, applicableFields, defectsFor, fieldsFor, modesOf, targetsField, type ModeKey } from '@/lib/defectCompat';

const num = (v: string) => (v.trim() === '' ? NaN : Number(v));
const show = (n: number) => (Number.isNaN(n) ? '' : String(n));
const VISIBLE_RULES = 8;
const BATCH_LEVEL = ['VOLUME_SPIKE', 'TIMESTAMP_GAP', 'DISTRIBUTION_SHIFT', 'MISSING_BATCH'];
const CLASS_ORDER = ['bad', 'anomaly', 'boundary_valid'] as const;

interface Props {
  catalog: Catalog | undefined;
  pending: boolean;
  error: unknown;
  onRetry: () => void;
  scenario: Scenario;
  schema: CanonicalSchema;
  mode: ModeKey | undefined;
  set: (patch: Partial<Scenario>) => void;
  setRule: (id: string, patch: Partial<DefectRule>) => void;
  addRule: () => void;
  /** adds a rule for this catalog defect on the first entity it fits; returns the new rule id, or null if nothing fits */
  addRuleFor: (defectId: string) => string | null;
}

/** Defect rules: only defects that fit the mode, the entity and the field are offered. Ids are the backend's own. */
export function DefectRules({ catalog, pending, error, onRetry, scenario, schema, mode, set, setRule, addRule, addRuleFor }: Props) {
  const [browsing, setBrowsing] = useState(false);
  const count = scenario.defects.length;
  // Wide screens: the first eight rules show; the rest scroll under a pinned header.
  const rows = useRowCap(count, VISIBLE_RULES, '(min-width: 64rem)', [catalog]);
  const fitting = catalog ? catalog.defects.filter((d) => !mode || modesOf(d).includes(mode)).length : 0;
  return (
    <>
      <PanelCard title={`Defect rules${scenario.defects.length ? ` (${scenario.defects.length})` : ''}`} aside={
        <span className="flex gap-2">
          <Button size="sm" variant="accent" onClick={() => setBrowsing(true)} disabled={!catalog} aria-haspopup="dialog"><IconBook /> Defect catalog{catalog ? <span className="rounded-full bg-surface px-1.5 font-mono text-[10.5px] leading-4 text-brand">{fitting}</span> : null}</Button>
          <Button size="sm" onClick={addRule} disabled={!catalog}><IconPlus /> Add rule</Button>
        </span>
      }>
        {pending && <Skeleton className="h-16" label="Loading defect catalog" />}
        {!!error && <ErrorState error={error} onRetry={onRetry} />}
        {catalog && scenario.defects.length === 0 && <p className="text-sm text-muted">No defect rules. Add one to plant defects; percentages above only set the budget.</p>}
        {catalog && scenario.defects.length > 0 && (
          <>
          <div ref={rows.box} style={rows.boxProps.style} className={cx('-mx-1', rows.boxProps.className)}>
            <div aria-hidden className="sticky top-0 z-10 hidden gap-x-1.5 bg-surface px-1 pb-1.5 text-[11.5px] font-medium text-faint lg:grid lg:grid-cols-[3.6rem_minmax(0,2.4fr)_minmax(0,1.2fr)_minmax(0,1.2fr)_3.75rem_3.75rem_4.25rem]">
              <span className="pl-1">Rule</span><span className="pl-2">Defect</span><span className="pl-2">Entity</span><span className="pl-2">Field</span><span className="pl-2">Count</span><span className="pl-2">% rows</span><span />
            </div>
            <ul className="space-y-1 lg:space-y-0">
              {scenario.defects.map((d) => {
                const cls = classOfDefect(catalog, d.defectId);
                const ent = schema.entities.find((e) => e.name === d.entity);
                const spec = catalog.defects.find((x) => x.defect_id === d.defectId);
                const offered = defectsFor(catalog, mode, schema, d.entity);
                const options = spec && !offered.some((x) => x.defect_id === spec.defect_id) ? [...offered, spec] : offered;
                const misfit = !!spec && !offered.some((x) => x.defect_id === spec.defect_id);
                const fieldLevel = !!spec && targetsField(spec);
                const fields = spec && ent ? fieldsFor(spec, ent, schema) : [];
                const fieldOptions = d.field && !fields.some((f) => f.name === d.field) ? [...fields, ...(ent?.fields.filter((f) => f.name === d.field) ?? [])] : fields;
                const csvKey = d.defectId === 'MISSING_FIELD' && scenario.formats.some((f) => f === 'csv' || f === 'xlsx');
                return (
                  <li key={d.id} data-row className="grid grid-cols-2 gap-x-2 gap-y-2 rounded-xl border border-line p-3 transition-colors duration-150 lg:items-center lg:gap-x-1.5 lg:gap-y-0.5 lg:rounded-lg lg:border-0 lg:px-1 lg:py-1 lg:hover:bg-surface-2 lg:focus-within:bg-surface-2 lg:grid-cols-[3.6rem_minmax(0,2.4fr)_minmax(0,1.2fr)_minmax(0,1.2fr)_3.75rem_3.75rem_4.25rem] lg:[&_label]:sr-only">
                    <span className="inline-flex items-center gap-1.5 self-center justify-self-start rounded-md bg-surface-2 px-2 py-1 font-mono text-[11.5px] font-medium lg:ml-1"><ClassGlyph cls={cls} size={10} />{d.id}</span>
                    <Select quiet className="col-span-2 lg:col-span-1" label="Defect" value={d.defectId} onChange={(ev) => {
                      const next = catalog.defects.find((x) => x.defect_id === ev.target.value);
                      setRule(d.id, { defectId: ev.target.value, ...(next && !targetsField(next) ? { field: undefined } : {}) });
                    }}>
                      {CLASS_ORDER.map((c) => {
                        const group = options.filter((x) => x.class === c);
                        return group.length ? <optgroup key={c} label={CLASS_LABEL[c]}>{group.map((x) => <option key={x.defect_id} value={x.defect_id}>{x.name}</option>)}</optgroup> : null;
                      })}
                    </Select>
                    <Select quiet label="Entity" value={d.entity} onChange={(ev) => {
                      const keep = spec && defectsFor(catalog, mode, schema, ev.target.value).some((x) => x.defect_id === spec.defect_id);
                      const fallback = keep ? spec : defectsFor(catalog, mode, schema, ev.target.value)[0];
                      setRule(d.id, { entity: ev.target.value, field: undefined, ...(fallback ? { defectId: fallback.defect_id } : {}) });
                    }}>{schema.entities.map((e) => <option key={e.name}>{e.name}</option>)}</Select>
                    <Select quiet label="Field" value={fieldLevel ? d.field ?? '' : ''} disabled={!fieldLevel} onChange={(ev) => setRule(d.id, { field: ev.target.value || undefined })}>
                      <option value="">{fieldLevel ? 'any field' : 'whole record'}</option>
                      {fieldOptions.map((f) => <option key={f.name}>{f.name}</option>)}
                    </Select>
                    <Input quiet label="Count" type="number" min={0} placeholder="auto" value={show(d.count ?? NaN)} onChange={(ev) => { const v = num(ev.target.value); setRule(d.id, { count: Number.isNaN(v) ? undefined : v }); }} />
                    <Input quiet label="% rows" type="number" min={0} max={100} placeholder="auto" value={show(d.pct ?? NaN)} onChange={(ev) => { const v = num(ev.target.value); setRule(d.id, { pct: Number.isNaN(v) ? undefined : v }); }} />
                    <span className="col-start-2 row-start-1 flex items-center justify-end gap-0.5 lg:col-start-7">
                      {spec && (
                        <Tooltip align="end" text={`${spec.defect_id}: ${spec.description}${spec.expected_check ? ` Expected check: ${spec.expected_check}.` : ''}`}>
                          <button type="button" aria-label={`About ${spec.name}`} className="grid size-8 place-items-center rounded-full text-faint transition-colors duration-150 hover:bg-surface-3 hover:text-ink"><IconInfo size={15} /></button>
                        </Tooltip>
                      )}
                      <Button className="!size-8 !min-h-8 !px-0 text-faint hover:text-bad" size="sm" variant="ghost" aria-label={`Remove rule ${d.id}`} onClick={() => set({ defects: scenario.defects.filter((x) => x.id !== d.id) })}><IconTrash size={15} /></Button>
                    </span>
                    {mode === 'pipeline' && BATCH_LEVEL.includes(d.defectId) && <Input quiet className="lg:col-span-2 lg:col-start-2" label="Batch (0 = first)" type="number" min={0} placeholder="batch: engine picks" value={show(d.batch ?? NaN)} onChange={(ev) => { const v = num(ev.target.value); setRule(d.id, { batch: Number.isNaN(v) ? undefined : v }); }} />}
                    {spec && (misfit || csvKey) && (
                      <p className="col-span-2 flex items-start gap-1.5 pb-1 text-xs font-medium text-warn lg:col-span-6 lg:col-start-2 lg:pl-2">
                        <span aria-hidden className="mt-[5px] inline-block size-1.5 flex-none rotate-45 bg-warn-fill" />
                        <span>{misfit && 'This defect does not normally fit this mode or entity.'}{misfit && csvKey && ' '}{csvKey && 'A key cannot be absent in CSV or XLSX, so this will not apply while those formats are selected.'}</span>
                      </p>
                    )}
                  </li>
                );
              })}
            </ul>
          </div>
          <p className="mt-2 flex flex-wrap justify-between gap-x-4 gap-y-1 border-t border-line pt-2 text-xs text-faint">
            <span>Empty count and % use the budget. Hover <IconInfo size={12} className="inline -mt-px" /> for what a defect does.</span>
            {rows.capped && <span className="font-medium text-muted">Showing {VISIBLE_RULES} of {count} · scroll for more</span>}
          </p>
          </>
        )}
      </PanelCard>
      {catalog && <CatalogDrawer open={browsing} onClose={() => setBrowsing(false)} catalog={catalog} mode={mode} schema={schema} used={new Set(scenario.defects.map((d) => d.defectId))} onAdd={addRuleFor} />}
    </>
  );
}

type ClassFilter = 'all' | (typeof CLASS_ORDER)[number];

/** The shared defect catalog in a side drawer: search, filter by class, and add any defect that fits as a rule. */
function CatalogDrawer({ open, onClose, catalog, mode, schema, used, onAdd }: { open: boolean; onClose: () => void; catalog: Catalog; mode: ModeKey | undefined; schema: CanonicalSchema; used: Set<string>; onAdd: (defectId: string) => string | null }) {
  const toast = useToast();
  const [q, setQ] = useState('');
  const [cls, setCls] = useState<ClassFilter>('all');
  const [everyMode, setEveryMode] = useState(false);
  const here = useMemo(() => catalog.defects.filter((d) => everyMode || !mode || modesOf(d).includes(mode)), [catalog, mode, everyMode]);
  const needle = q.trim().toLowerCase();
  const shown = here.filter((d) => (cls === 'all' || d.class === cls) && (!needle || `${d.name} ${d.defect_id} ${d.description}`.toLowerCase().includes(needle)));
  const count = (c: ClassFilter) => here.filter((d) => c === 'all' || d.class === c).length;
  const add = (d: DefectSpec) => {
    const id = onAdd(d.defect_id);
    toast.push(id ? { tone: 'success', text: `Added ${d.name} as rule ${id}.` } : { tone: 'error', text: `${d.name} does not fit any entity in this schema.` });
  };
  return (
    <Drawer open={open} onClose={onClose} title="Defect catalog"
      description={<>{here.length} of {catalog.defects.length} defects {everyMode ? 'in every mode' : 'fit this mode'} · catalog version {catalog.catalog_version}. Compatibility is checked against your schema.</>}
      toolbar={
        <div className="flex flex-wrap items-center gap-x-4 gap-y-2.5">
          <label className="relative min-w-[14rem] flex-1">
            <span className="sr-only">Search defects</span>
            <IconSearch size={15} className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-faint" />
            <input type="search" value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search by name, id or description"
              className="min-h-9 w-full rounded-full border border-line bg-surface pl-9 pr-3 text-sm placeholder:text-faint hover:border-line-strong focus-visible:border-brand focus-visible:outline-none focus-visible:ring-3 focus-visible:ring-brand/20" />
          </label>
          <div role="group" aria-label="Filter by class" className="flex gap-1 rounded-full bg-surface-3/80 p-1">
            {(['all', ...CLASS_ORDER] as const).map((c) => (
              <button key={c} type="button" aria-pressed={cls === c} onClick={() => setCls(c)}
                className={cx('inline-flex items-center gap-1.5 whitespace-nowrap rounded-full px-3 py-1 text-[12.5px] font-medium transition-[background-color,color,box-shadow] duration-150', cls === c ? 'bg-surface text-ink shadow-sf-sm' : 'text-muted hover:text-ink')}>
                {c !== 'all' && <ClassGlyph cls={c} size={9} />}<span title={c === 'all' ? undefined : CLASS_LABEL[c]}>{c === 'all' ? 'All' : c === 'boundary_valid' ? 'Boundary' : c === 'bad' ? 'Bad' : 'Anomaly'}</span><span className="font-mono text-[11px] text-faint">{count(c)}</span>
              </button>
            ))}
          </div>
          {mode && (
            <label className="flex cursor-pointer items-center gap-2 text-[13px] text-muted">
              <input type="checkbox" checked={everyMode} onChange={(e) => setEveryMode(e.target.checked)} className="size-4 accent-[var(--brand)]" />
              Include other modes
            </label>
          )}
        </div>
      }>
      {shown.length === 0 ? (
        <p className="py-10 text-center text-sm text-muted">No defect matches {needle ? <>"{q}"</> : 'this filter'}.</p>
      ) : (
        <ul className="grid gap-3 lg:grid-cols-2">
          {shown.map((d) => <CatalogCard key={d.defect_id} d={d} schema={schema} inUse={used.has(d.defect_id)} fits={schema.entities.some((e) => defectsFor(catalog, undefined, schema, e.name).some((x) => x.defect_id === d.defect_id))} onAdd={() => add(d)} />)}
        </ul>
      )}
    </Drawer>
  );
}

function CatalogCard({ d, schema, inUse, fits, onAdd }: { d: DefectSpec; schema: CanonicalSchema; inUse: boolean; fits: boolean; onAdd: () => void }) {
  const where = applicableFields(d, schema);
  return (
    <li className="sf-card flex flex-col p-4">
      <div className="flex items-start gap-3">
        <span className="mt-0.5 grid size-7 flex-none place-items-center rounded-lg bg-surface-2"><ClassGlyph cls={d.class as (typeof CLASS_ORDER)[number]} size={11} /></span>
        <div className="min-w-0 flex-1">
          <p className="flex flex-wrap items-center gap-x-2 gap-y-0.5 text-[14px] font-medium">{d.name}{inUse && <Badge tone="info">in use</Badge>}</p>
          <p className="break-all font-mono text-[11px] text-faint">{d.defect_id}</p>
        </div>
        <Button size="sm" className="!min-h-7 !px-2.5 !text-xs" disabled={!fits} title={fits ? undefined : 'Nothing in your schema fits this defect'} onClick={onAdd} aria-label={`Add rule: ${d.name}`}><IconPlus size={13} /> Add rule</Button>
      </div>
      <p className="mt-2.5 text-[13px] leading-snug">{d.description}</p>
      <dl className="mt-3 grid grid-cols-[6.5rem_minmax(0,1fr)] gap-x-3 gap-y-1 border-t border-line pt-2.5 text-[12px]">
        <dt className="text-faint">Targets</dt><dd className="text-muted">{d.targeting ?? 'n/a'} · {String(d.compatible_types ?? 'n/a')}</dd>
        {d.expected_check && <><dt className="text-faint">Expected check</dt><dd className="font-mono text-muted">{d.expected_check}</dd></>}
        <dt className="text-faint">In your schema</dt>
        <dd className="break-words">{where.length === 0 ? <span className="text-faint">{targetsField(d) ? 'nothing fits' : 'whole records'}</span> : <span className="font-mono text-muted">{where.slice(0, 5).join(', ')}{where.length > 5 ? ` +${where.length - 5} more` : ''}</span>}</dd>
      </dl>
    </li>
  );
}

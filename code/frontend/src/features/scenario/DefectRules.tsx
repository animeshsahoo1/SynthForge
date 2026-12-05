import { Badge, Button, Input, Select, Skeleton } from '@/components/ui';
import { ErrorState } from '@/components/feedback';
import { ClassGlyph, IconPlus, IconTrash } from '@/components/icons';
import { PanelCard } from '@/app/StepFrame';
import type { DefectRule, Scenario } from '@/lib/api';
import type { CanonicalSchema, Catalog, DefectSpec } from '@/lib/types';
import { classOfDefect } from '@/lib/budget';
import { CLASS_LABEL, applicableFields, defectsFor, fieldsFor, modesOf, targetsField, type ModeKey } from '@/lib/defectCompat';

const num = (v: string) => (v.trim() === '' ? NaN : Number(v));
const show = (n: number) => (Number.isNaN(n) ? '' : String(n));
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
}

/** Defect rules: only defects that fit the mode, the entity and the field are offered. Ids are the backend's own. */
export function DefectRules({ catalog, pending, error, onRetry, scenario, schema, mode, set, setRule, addRule }: Props) {
  return (
    <>
      <PanelCard title="Defect rules" aside={<Button size="sm" onClick={addRule} disabled={!catalog}><IconPlus /> Add rule</Button>}>
        {pending && <Skeleton className="h-16" label="Loading defect catalog" />}
        {!!error && <ErrorState error={error} onRetry={onRetry} />}
        {catalog && scenario.defects.length === 0 && <p className="text-sm text-muted">No defect rules. Add one to plant defects; percentages above only set the budget.</p>}
        <ul className="space-y-2">
          {catalog && scenario.defects.map((d) => {
            const cls = classOfDefect(catalog, d.defectId);
            const ent = schema.entities.find((e) => e.name === d.entity);
            const spec = catalog.defects.find((x) => x.defect_id === d.defectId);
            const offered = defectsFor(catalog, mode, schema, d.entity);
            const options = spec && !offered.some((x) => x.defect_id === spec.defect_id) ? [...offered, spec] : offered;
            const misfit = !!spec && !offered.some((x) => x.defect_id === spec.defect_id);
            const fieldLevel = !!spec && targetsField(spec);
            const fields = spec && ent ? fieldsFor(spec, ent, schema) : [];
            const fieldOptions = d.field && !fields.some((f) => f.name === d.field) ? [...fields, ...(ent?.fields.filter((f) => f.name === d.field) ?? [])] : fields;
            return (
              <li key={d.id} className="grid grid-cols-2 gap-x-3 gap-y-2 rounded-lg border border-line p-3 sm:grid-cols-12 sm:items-end">
                <span className="col-span-2 flex items-center gap-1 pb-2 font-mono text-xs sm:col-span-2"><ClassGlyph cls={cls} size={12} />{d.id}</span>
                <Select className="col-span-2 sm:col-span-9" label="Defect" value={d.defectId} onChange={(ev) => {
                  const next = catalog.defects.find((x) => x.defect_id === ev.target.value);
                  setRule(d.id, { defectId: ev.target.value, ...(next && !targetsField(next) ? { field: undefined } : {}) });
                }}>
                  {CLASS_ORDER.map((c) => {
                    const group = options.filter((x) => x.class === c);
                    return group.length ? <optgroup key={c} label={CLASS_LABEL[c]}>{group.map((x) => <option key={x.defect_id} value={x.defect_id}>{x.name}</option>)}</optgroup> : null;
                  })}
                </Select>
                <Select className="sm:col-span-4" label="Entity" value={d.entity} onChange={(ev) => {
                  const keep = spec && defectsFor(catalog, mode, schema, ev.target.value).some((x) => x.defect_id === spec.defect_id);
                  const fallback = keep ? spec : defectsFor(catalog, mode, schema, ev.target.value)[0];
                  setRule(d.id, { entity: ev.target.value, field: undefined, ...(fallback ? { defectId: fallback.defect_id } : {}) });
                }}>{schema.entities.map((e) => <option key={e.name}>{e.name}</option>)}</Select>
                <Select className="sm:col-span-4" label="Field" value={fieldLevel ? d.field ?? '' : ''} disabled={!fieldLevel} onChange={(ev) => setRule(d.id, { field: ev.target.value || undefined })}>
                  <option value="">{fieldLevel ? '(any)' : '(whole record)'}</option>
                  {fieldOptions.map((f) => <option key={f.name}>{f.name}</option>)}
                </Select>
                <Input className="sm:col-span-2" label="Count" type="number" min={0} value={show(d.count ?? NaN)} onChange={(ev) => { const v = num(ev.target.value); setRule(d.id, { count: Number.isNaN(v) ? undefined : v }); }} />
                <Input className="sm:col-span-2" label="% rows" type="number" min={0} max={100} value={show(d.pct ?? NaN)} onChange={(ev) => { const v = num(ev.target.value); setRule(d.id, { pct: Number.isNaN(v) ? undefined : v }); }} />
                {mode === 'pipeline' && BATCH_LEVEL.includes(d.defectId) && <Input className="sm:col-span-3" label="Batch (0 = first)" type="number" min={0} placeholder="engine picks" value={show(d.batch ?? NaN)} onChange={(ev) => { const v = num(ev.target.value); setRule(d.id, { batch: Number.isNaN(v) ? undefined : v }); }} />}
                <Button className="col-span-2 sm:col-span-1 sm:col-start-12 sm:row-start-1 sm:justify-self-end" size="sm" variant="ghost" aria-label={`Remove rule ${d.id}`} onClick={() => set({ defects: scenario.defects.filter((x) => x.id !== d.id) })}><IconTrash /></Button>
                {spec && (
                  <p className="col-span-2 text-xs text-muted sm:col-span-12">
                    <span className="font-mono">{spec.defect_id}</span> · {spec.description}
                    {spec.expected_check && <> Expected check: <span className="font-mono">{spec.expected_check}</span>.</>}
                    {misfit && <span className="ml-1 font-medium text-warn">This defect does not normally fit this mode or entity.</span>}
                    {d.defectId === 'MISSING_FIELD' && scenario.formats.some((f) => f === 'csv' || f === 'xlsx') && <span className="ml-1 font-medium text-warn">A key cannot be absent in CSV or XLSX, so this will not apply while those formats are selected.</span>}
                  </p>
                )}
              </li>
            );
          })}
        </ul>
      </PanelCard>
      {catalog && <CatalogPanel catalog={catalog} mode={mode} schema={schema} />}
    </>
  );
}

function CatalogPanel({ catalog, mode, schema }: { catalog: Catalog; mode: ModeKey | undefined; schema: CanonicalSchema }) {
  const here = catalog.defects.filter((d) => !mode || modesOf(d).includes(mode));
  return (
    <details className="sf-glow rounded-xl border border-line bg-surface p-5">
      <summary className="cursor-pointer font-semibold">Defect catalog for this mode ({here.length} of {catalog.defects.length})</summary>
      <p className="mt-2 text-[13px] text-muted">Read from the shared catalog (version {catalog.catalog_version}). Compatibility comes from each defect's own type and targeting rules, checked against your schema.</p>
      <div className="mt-3 space-y-4">
        {CLASS_ORDER.map((c) => {
          const group = here.filter((d) => d.class === c);
          if (!group.length) return null;
          return (
            <section key={c} aria-label={CLASS_LABEL[c]}>
              <h3 className="mb-1.5 flex items-center gap-1.5 text-[13px] font-semibold"><ClassGlyph cls={c} size={12} />{CLASS_LABEL[c]} <Badge>{group.length}</Badge></h3>
              <ul className="divide-y divide-line/70 rounded-lg border border-line">
                {group.map((d) => <CatalogRow key={d.defect_id} d={d} schema={schema} />)}
              </ul>
            </section>
          );
        })}
      </div>
    </details>
  );
}

function CatalogRow({ d, schema }: { d: DefectSpec; schema: CanonicalSchema }) {
  const where = applicableFields(d, schema);
  return (
    <li className="grid gap-x-4 gap-y-1 p-3 text-[13px] md:grid-cols-[14rem_minmax(0,1fr)]">
      <div className="min-w-0"><p className="font-medium">{d.name}</p><p className="break-all font-mono text-xs text-muted">{d.defect_id}</p></div>
      <div className="min-w-0">
        <p>{d.description}</p>
        <p className="mt-1 text-xs text-muted">Targets: {d.targeting ?? 'n/a'} · Types: {String(d.compatible_types ?? 'n/a')}</p>
        <p className="mt-0.5 break-words text-xs">
          <span className="text-muted">In your schema: </span>
          {where.length === 0 ? <span className="text-muted">nothing fits</span> : <span className="font-mono">{where.slice(0, 6).join(', ')}{where.length > 6 ? ` +${where.length - 6} more` : ''}</span>}
        </p>
      </div>
    </li>
  );
}

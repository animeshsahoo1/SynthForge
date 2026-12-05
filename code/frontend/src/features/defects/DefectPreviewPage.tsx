import { useMemo, useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { StepFrame, PanelCard } from '@/app/StepFrame';
import { Badge, Card, Select, Skeleton, Tabs, TabPanel } from '@/components/ui';
import { EmptyState, ErrorState } from '@/components/feedback';
import { ClassGlyph } from '@/components/icons';
import { ClassLegend, DataTable } from '@/components/DataTable';
import { CLASSES, type RecordClass } from '@/lib/classes';
import { api, type PreviewTable } from '@/lib/api';
import { useDraft } from '@/state/draft';

type Cls = 'bad' | 'anomaly' | 'boundary_valid';
const CLS: Cls[] = ['bad', 'anomaly', 'boundary_valid'];

/** Keep only flags of the chosen classes (cells of other classes render as plain values). */
function filterClass(t: PreviewTable, cls: Cls | 'all'): PreviewTable {
  if (cls === 'all') return t;
  return {
    ...t,
    rows: t.rows.map((r) => ({
      ...r,
      flags: Object.fromEntries(Object.entries(r.flags).filter(([, f]) => f.class === cls)),
      rowFlags: r.rowFlags.filter((f) => f.class === cls),
    })),
  };
}

export function DefectPreviewPage() {
  const { draft, dispatch } = useDraft();
  const schema = draft.schema!;
  const scenario = draft.scenario!;
  const q = useQuery({ queryKey: ['defect-preview', draft.mode, JSON.stringify(scenario), schema.schema_id], queryFn: () => api.getDefectPreview({ mode: draft.mode!, schema, scenario }) });
  const [cls, setCls] = useState<Cls | 'all'>('all');
  const [view, setView] = useState<'all' | 'flagged'>('flagged');
  const [tab, setTab] = useState('');
  const data = q.data;
  const tables = useMemo(() => (data?.tables ?? []).map((t) => filterClass(t, cls)), [data, cls]);
  const active = tables.find((t) => t.entity === tab) ?? tables.find((t) => t.rows.some((r) => Object.keys(r.flags).length || r.rowFlags.length)) ?? tables[0];
  const findings = (data?.findings ?? []).filter((f) => cls === 'all' || f.class === cls);
  const total = data ? data.counts.bad + data.counts.anomaly + data.counts.boundary_valid : 0;

  return (
    <StepFrame
      id="defect-preview"
      nextLabel="Looks right, continue to Generate"
      proceed={{ ok: !!data, reasons: q.isError ? ['The defect preview could not be loaded.'] : ['Wait for the defect preview to load.'] }}
      onNext={() => dispatch({ type: 'confirmDefects', value: true })}
    >
      <Card className="flex flex-wrap items-center gap-3">
        <p className="min-w-0 flex-1 text-sm">The planted defects, marked where they land. Check that they are what you meant to plant. If not, change the scenario and look again.</p>
        {data && <Badge tone={data.source === 'fixture' ? 'warn' : 'info'}>{data.source === 'fixture' ? 'Fixture sample' : 'Live preview'}</Badge>}
      </Card>

      {q.isPending && <div aria-busy="true" className="space-y-2"><Skeleton className="h-16" label="Loading defect preview" /><Skeleton className="h-64" /></div>}
      {q.isError && <ErrorState error={q.error} onRetry={() => q.refetch()} />}

      {data && (
        <>
          <div className="grid gap-3 sm:grid-cols-3" role="group" aria-label="Planted counts">
            {CLS.map((c) => (
              <Card key={c} className="flex items-center gap-3">
                <span className="grid size-9 place-items-center rounded-md" style={{ background: CLASSES[c].bgVar, color: CLASSES[c].colorVar }}><ClassGlyph cls={c as RecordClass} size={18} /></span>
                <div><p className="text-2xl font-semibold tabular-nums">{data.counts[c]}</p><p className="text-xs text-muted">{CLASSES[c].label}: {CLASSES[c].meaning}</p></div>
              </Card>
            ))}
          </div>

          {total === 0 && <EmptyState title="No defects planned">The scenario plants nothing, so every record stays valid. Go back to the scenario to add defect rules or raise a percentage.</EmptyState>}

          <PanelCard title="Records" aside={<ClassLegend classes={['bad', 'anomaly', 'boundary_valid']} />}>
            <div className="mb-3 grid gap-3 sm:grid-cols-2 sm:max-w-md">
              <Select label="Show class" value={cls} onChange={(e) => setCls(e.target.value as Cls | 'all')}>
                <option value="all">All classes</option>{CLS.map((c) => <option key={c} value={c}>{CLASSES[c].label}</option>)}
              </Select>
              <Select label="Rows" value={view} onChange={(e) => setView(e.target.value as 'all' | 'flagged')}>
                <option value="flagged">Only rows with defects</option><option value="all">All rows</option>
              </Select>
            </div>
            {active && (
              <>
                <Tabs label="Entities" value={active.entity} onChange={setTab} tabs={tables.map((t) => ({ id: t.entity, label: t.entity }))} />
                <TabPanel id={active.entity}><DataTable table={active} filter={view} caption={`Records of ${active.entity} with planted defects`} /></TabPanel>
              </>
            )}
            <p className="mt-2 text-xs text-muted">Hover or focus a marked cell for the original value, the injected value and the check that should catch it.</p>
          </PanelCard>

          {findings.length > 0 && (
            <PanelCard title={`Batch and entity-level findings (${findings.length})`}>
              <p className="mb-2 text-xs text-muted">These defects have no single row to highlight, for example a missing batch or a removed parent record.</p>
              <div className="max-h-72 overflow-auto">
                <table className="w-full min-w-[32rem] text-left text-sm">
                  <caption className="sr-only">Findings without a row</caption>
                  <thead className="sticky top-0 bg-surface text-xs uppercase text-muted"><tr><th className="py-1.5 pr-3">Class</th><th className="pr-3">Defect</th><th className="pr-3">Where</th><th>What happens</th></tr></thead>
                  <tbody>{findings.map((f) => (
                    <tr key={f.ledgerId} className="border-t border-line/60 align-top">
                      <td className="py-1.5 pr-3"><span className="inline-flex items-center gap-1" style={{ color: CLASSES[f.class].colorVar }}><ClassGlyph cls={f.class} size={12} />{CLASSES[f.class].label}</span></td>
                      <td className="pr-3">{f.defectName}</td><td className="pr-3 font-mono text-xs">{f.entity} {f.ref}</td><td className="text-[13px]">{f.explanation}</td>
                    </tr>))}</tbody>
                </table>
              </div>
            </PanelCard>
          )}
          {data.notes.length > 0 && <ul className="list-disc pl-5 text-xs text-muted">{data.notes.map((n) => <li key={n}>{n}</li>)}</ul>}
        </>
      )}
    </StepFrame>
  );
}

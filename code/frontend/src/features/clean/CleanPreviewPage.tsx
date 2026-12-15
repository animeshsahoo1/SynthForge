import { useMemo, useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { StepFrame, PanelCard } from '@/app/StepFrame';
import { Badge, Skeleton, Tabs, TabPanel } from '@/components/ui';
import { EmptyState, ErrorState } from '@/components/feedback';
import { ClassLegend, DataTable } from '@/components/DataTable';
import { api } from '@/lib/api';
import { useDraft } from '@/state/draft';
import { useEnsureScenario } from '@/state/useScenario';
import { ChenDiagram } from './ChenDiagram';

export function CleanPreviewPage() {
  const { draft, dispatch } = useDraft();
  const { scenario, isLoading: scLoading, error: scError, retry } = useEnsureScenario();
  const schema = draft.schema!;
  const q = useQuery({
    queryKey: ['clean-preview', draft.mode, schema.schema_id, JSON.stringify(schema.entities.map((e) => [e.name, e.fields.length])), scenario?.seed],
    queryFn: () => api.getCleanPreview({ mode: draft.mode!, schema, scenario: scenario! }),
    enabled: !!scenario,
  });
  const tables = q.data?.tables ?? [];
  const [tab, setTab] = useState<string>('');
  const active = tables.find((t) => t.entity === tab) ?? tables[0];
  const counts = useMemo(() => Object.fromEntries(tables.map((t) => [t.entity, t.totalRows])), [tables]);
  const ready = !!q.data && tables.some((t) => t.rows.length > 0);

  return (
    <StepFrame
      id="clean-preview"
      nextLabel="Looks right, continue to Scenario"
      proceed={{ ok: ready, reasons: q.isError || scError ? ['The preview could not be loaded.'] : ['Wait for the valid sample to load, then review it.'] }}
      onNext={() => { dispatch({ type: 'confirmClean', value: true }); }}
    >
      <div className="flex flex-wrap items-center gap-3">
        <p className="min-w-0 max-w-3xl flex-1 text-[15px] text-muted">Every record below follows the schema and its relationships. If something looks wrong, go back and fix the schema before choosing defects.</p>
        <Badge tone="ok">All valid</Badge>
        {q.data && <Badge tone={q.data.source === 'fixture' ? 'warn' : 'info'}>{q.data.source === 'fixture' ? 'Fixture sample' : 'Live preview'}</Badge>}
      </div>

      {(q.isPending || scLoading) && !q.isError && !scError && (
        <div className="space-y-2" aria-busy="true"><Skeleton className="h-9 w-2/3" label="Loading valid sample" /><Skeleton className="h-64" /></div>
      )}
      {(q.isError || scError) && <ErrorState error={q.error ?? scError} onRetry={() => { retry(); q.refetch(); }} />}
      {q.data && !tables.length && <EmptyState title="Nothing to preview">The generator returned no valid records for this schema.</EmptyState>}

      {q.data && active && (
        <PanelCard title="Valid records" aside={<ClassLegend classes={['valid']} />}>
          <Tabs label="Entities" value={active.entity} onChange={setTab} tabs={tables.map((t) => ({ id: t.entity, label: <span>{t.entity} <span className="text-xs text-muted">({t.totalRows})</span></span> }))} />
          <TabPanel id={active.entity}><DataTable table={active} caption={`Valid sample of ${active.entity}`} /></TabPanel>
          {q.data.notes.length > 0 && <ul className="mt-3 list-disc pl-5 text-xs text-muted">{q.data.notes.map((n) => <li key={n}>{n}</li>)}</ul>}
        </PanelCard>
      )}

      {schema.entities.length > 0 && (
        <PanelCard title="Entity-relationship diagram (Chen notation)">
          <ChenDiagram schema={schema} counts={counts} />
          {schema.relationships.length > 0 && <div className="mt-3 overflow-x-auto">
            <table className="w-full min-w-[30rem] text-left text-sm">
              <caption className="sr-only">Relationships</caption>
              <thead className="border-b border-line text-xs text-muted"><tr><th className="py-1.5 pr-3">Id</th><th className="pr-3">Parent</th><th className="pr-3">Child</th><th className="pr-3">Cardinality</th><th>Parent required</th></tr></thead>
              <tbody>{schema.relationships.map((r) => (
                <tr key={r.relationship_id} className="border-b border-line/60"><td className="py-1.5 pr-3 font-mono">{r.relationship_id}</td><td className="pr-3">{r.parent}</td><td className="pr-3">{r.child}</td><td className="pr-3">{r.cardinality.replace(/_/g, ' ')}</td><td>{r.optional_parent ? 'Optional' : 'Required'}</td></tr>
              ))}</tbody>
            </table>
          </div>}
        </PanelCard>
      )}
    </StepFrame>
  );
}

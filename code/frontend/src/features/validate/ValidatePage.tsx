import type { ReactNode } from 'react';
import { useMemo } from 'react';
import { useQuery } from '@tanstack/react-query';
import { StepFrame, PanelCard } from '@/app/StepFrame';
import { Badge, Card, Skeleton } from '@/components/ui';
import { EmptyState, ErrorState } from '@/components/feedback';
import { IconCheck } from '@/components/icons';
import { api } from '@/lib/api';
import type { QualityReport } from '@/lib/types';
import { ReconcileTable, type ReconcileRow } from '@/components/ReconcileTable';
import { resolveBudget } from '@/lib/budget';
import { requestedByEntity } from '@/lib/capacity';
import { pctText, reconcile } from '@/lib/reconcile';
import { RerunPanel } from '@/features/configs/RerunPanel';
import { useDraft } from '@/state/draft';

function Table({ caption, head, children }: { caption: string; head: string[]; children: ReactNode }) {
  return (
    <div className="overflow-x-auto">
      <table className="w-full min-w-[34rem] text-left text-sm">
        <caption className="sr-only">{caption}</caption>
        <thead className="border-b border-line text-xs uppercase text-muted"><tr>{head.map((h) => <th key={h} scope="col" className="py-1.5 pr-3 font-medium">{h}</th>)}</tr></thead>
        <tbody>{children}</tbody>
      </table>
    </div>
  );
}
const Ok = ({ ok, yes = 'Match', no = 'Mismatch' }: { ok: boolean; yes?: string; no?: string }) => ok ? <Badge tone="ok"><IconCheck size={11} /> {yes}</Badge> : <Badge tone="bad">▲ {no}</Badge>;

export function ValidatePage() {
  const { draft } = useDraft();
  const run = draft.run!;
  const q = useQuery({ queryKey: ['quality-report', run.runId], queryFn: () => api.getQualityReport(run, draft.mode!) });
  const r = q.data;
  const s = r?.summary;
  const pass = !!s && s.missed_defects === 0 && s.unexplained_findings === 0;

  return (
    <StepFrame id="validate">
      {q.isPending && <div aria-busy="true" className="space-y-2"><Skeleton className="h-20" label="Loading quality report" /><Skeleton className="h-64" /></div>}
      {q.isError && <ErrorState error={q.error} onRetry={() => q.refetch()} />}
      {r && s && (
        <>
          <Card className={`flex flex-wrap items-center gap-3 border-2 ${pass ? 'border-ok/50' : 'border-bad/50'}`}>
            <div className="min-w-0 flex-1">
              <h2 className="text-lg font-semibold">{pass ? 'Found everything that was planted, flagged nothing that was not.' : 'The checks and the answer key disagree.'}</h2>
              <p className="text-[13px] text-muted">Report status: <span className="font-mono">{s.status}</span> · {s.missed_defects} missed · {s.unexplained_findings} unexplained</p>
            </div>
            {api.source === 'fixture' ? <Badge tone="warn">Organizer sample report (fixture), not a live validation</Badge> : <Badge tone="ok">Live validation of this run</Badge>}
          </Card>

          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4" role="group" aria-label="Summary">
            {([['Records', s.total_records], ['Validity rate', `${(s.validity_rate * 100).toFixed(2)}%`], ['Planted (ledger)', s.ledger_entries], ['Checks failed or flagged', s.checks_failed_or_flagged]] as const).map(([k, v]) => (
              <Card key={k}><p className="text-xs uppercase tracking-wide text-muted">{k}</p><p className="mt-1 text-2xl font-semibold tabular-nums">{typeof v === 'number' ? v.toLocaleString() : v}</p></Card>
            ))}
          </div>

          <ReconPanel report={r} />

          <PanelCard title="Planted versus caught">
            {r.defects_by_type.length === 0 ? <EmptyState title="No defects were planted">There is nothing to catch.</EmptyState> : (
              <Table caption="Defects planted and detected per type" head={['Defect', 'Requested', 'Injected', 'Detected', 'Result']}>
                {r.defects_by_type.map((d) => <tr key={d.defect_id} className="border-b border-line/60"><td className="py-1.5 pr-3 font-mono text-xs">{d.defect_id}</td><td className="pr-3 tabular-nums">{d.requested_rows}</td><td className="pr-3 tabular-nums">{d.injected_rows}</td><td className="pr-3 tabular-nums">{d.detected_rows}</td><td>{d.injected_rows < d.requested_rows ? <span className="text-warn" title="The generator could not place every row asked for: the field or its rows are tied to a rule, key or relationship that the defect would break.">▲ Only {d.injected_rows} of {d.requested_rows} planted</span> : <Ok ok={d.injected_rows === d.detected_rows} yes="Caught" no="Missed" />}</td></tr>)}
              </Table>
            )}
          </PanelCard>

          <PanelCard title="Requested versus generated">
            <Table caption="Requested and generated record counts" head={['Entity', 'Requested', 'Generated', 'Result']}>
              {r.volume.map((v) => <tr key={v.entity} className="border-b border-line/60"><td className="py-1.5 pr-3 font-mono text-xs">{v.entity}</td><td className="pr-3 tabular-nums">{String(v.requested)}</td><td className="pr-3 tabular-nums">{v.generated}</td><td>{typeof v.requested === 'number' ? <Ok ok={v.requested === v.generated} /> : <span className="text-xs text-muted">derived</span>}</td></tr>)}
            </Table>
          </PanelCard>

          {r.checks.length > 0 && (
            <PanelCard title={`Checks (${r.checks.length})`}>
              <div className="max-h-96 overflow-auto"><Table caption="Validator checks" head={['Entity', 'Check', 'Class', 'Expected', 'Actual', 'Result']}>
                {r.checks.map((c, i) => <tr key={i} className="border-b border-line/60"><td className="py-1.5 pr-3 font-mono text-xs">{c.entity}</td><td className="pr-3">{c.check}</td><td className="pr-3">{c.class}</td><td className="pr-3 tabular-nums">{c.expected}</td><td className="pr-3 tabular-nums">{c.actual}</td><td><Ok ok={c.match} /></td></tr>)}
              </Table></div>
            </PanelCard>
          )}

          {r.referential_integrity.length > 0 && (
            <PanelCard title="Referential integrity">
              <Table caption="Relationship integrity" head={['Relationship', 'Parent → child', 'Cardinality', 'Expected violations', 'Found', 'Result']}>
                {r.referential_integrity.map((x) => <tr key={x.relationship_id} className="border-b border-line/60"><td className="py-1.5 pr-3 font-mono text-xs">{x.relationship_id}</td><td className="pr-3">{x.parent} → {x.child}</td><td className="pr-3">{x.cardinality.replace(/_/g, ' ')}</td><td className="pr-3 tabular-nums">{x.violations_expected}</td><td className="pr-3 tabular-nums">{x.violations_found}</td><td><Ok ok={x.violations_expected === x.violations_found} /></td></tr>)}
              </Table>
            </PanelCard>
          )}

          {r.rule_conformance.length > 0 && (
            <PanelCard title="Rule conformance">
              <Table caption="Rule conformance" head={['Rule', 'Entity', 'Description', 'Expected', 'Found', 'Result']}>
                {r.rule_conformance.map((x) => <tr key={x.rule_id} className="border-b border-line/60"><td className="py-1.5 pr-3 font-mono text-xs">{x.rule_id}</td><td className="pr-3">{x.entity}</td><td className="pr-3 text-[13px]">{x.description ?? '—'}</td><td className="pr-3 tabular-nums">{x.violations_expected}</td><td className="pr-3 tabular-nums">{x.violations_found}</td><td><Ok ok={x.violations_expected === x.violations_found} /></td></tr>)}
              </Table>
            </PanelCard>
          )}

          {r.batch_findings && r.batch_findings.length > 0 && (
            <PanelCard title={`Batch findings (${r.batch_findings.length})`}>
              <div className="max-h-80 overflow-auto"><Table caption="Batch findings" head={['Check', 'Where', 'Class', 'Detail']}>
                {r.batch_findings.map((b, i) => <tr key={i} className="border-b border-line/60 align-top"><td className="py-1.5 pr-3">{b.check}</td><td className="pr-3 font-mono text-xs">{b.ref}</td><td className="pr-3">{b.class}</td><td className="text-[13px]">{b.detail}</td></tr>)}
              </Table></div>
            </PanelCard>
          )}

          <PanelCard title="Reproducibility">
            <dl className="grid gap-x-6 gap-y-1 text-sm sm:grid-cols-[10rem_1fr]">
              <dt className="text-muted">Seed</dt><dd className="font-mono">{String(r.reproducibility?.seed ?? r.seed ?? draft.scenario?.seed)}</dd>
              <dt className="text-muted">Rule</dt><dd>{r.reproducibility?.rerun_rule ?? 'The same configuration and seed give identical files.'}</dd>
            </dl>
          </PanelCard>

          <RerunPanel />
        </>
      )}
    </StepFrame>
  );
}

function ReconPanel({ report }: { report: QualityReport }) {
  const { draft } = useDraft();
  const catalogQ = useQuery({ queryKey: ['catalog'], queryFn: () => api.getCatalog() });
  const m = reconcile(report);
  const want = useMemo(() => (draft.scenario ? requestedByEntity(resolveBudget(draft.scenario, catalogQ.data)) : {}), [draft.scenario, catalogQ.data]);
  const rows = useMemo<ReconcileRow[]>(() => {
    const ents = [...new Set([...(draft.schema?.entities.map((e) => e.name) ?? []), ...report.checks.map((c) => c.entity)])];
    return ents.map((entity) => {
      const cs = report.checks.filter((c) => c.entity === entity && c.class !== 'valid');
      const injected = cs.reduce((n, c) => n + c.expected, 0);
      return { entity, requested: want[entity] ?? 0, injected, detected: cs.reduce((n, c) => n + Math.min(c.expected, c.actual), 0), missed: cs.reduce((n, c) => n + Math.max(0, c.expected - c.actual), 0), unexplained: cs.reduce((n, c) => n + Math.max(0, c.actual - c.expected), 0) };
    });
  }, [draft.schema, report, want]);
  return (
    <>
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5" role="group" aria-label="Reconciliation metrics">
        {([['True positives', m.tp], ['False positives', m.fp], ['False negatives', m.fn], ['Precision', pctText(m.precision)], ['Recall', pctText(m.recall)]] as const).map(([k, v]) => (
          <Card key={k}><p className="text-xs uppercase tracking-wide text-muted">{k}</p><p className="mt-1 text-2xl font-semibold tabular-nums">{v}</p></Card>
        ))}
      </div>
      <p className="-mt-2 text-xs text-muted">F1 {pctText(m.f1)} · TP = planted rows the checks found, FN = planted rows missed, FP = findings no ledger entry explains. Computed from this report; n/a means nothing to measure.</p>
      <ReconcileTable title="Requested, injected and detected per entity" rows={rows} note="Injected and Detected count expected versus actual findings of the failing and flagged checks for each entity (one row can trigger more than one check)." />
    </>
  );
}

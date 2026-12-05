import { useMemo, useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { PanelCard } from '@/app/StepFrame';
import { Select } from '@/components/ui';
import { ClassGlyph } from '@/components/icons';
import { CLASSES } from '@/lib/classes';
import { api, type ModeId, type RunHandle } from '@/lib/api';
import type { LedgerRow } from '@/lib/types';

const cls = (c: string) => (c === 'anomaly' ? 'anomaly' : c === 'boundary_valid' ? 'boundary_valid' : 'bad') as 'bad' | 'anomaly' | 'boundary_valid';

/** Every planted defect with its answer: what was changed, and which check must react. Works for all four modes. */
export function LedgerPanel({ ledger }: { ledger: LedgerRow[] }) {
  const [filter, setFilter] = useState('all');
  const rows = filter === 'all' ? ledger : ledger.filter((l) => cls(l.case_class) === filter);
  return (
    <PanelCard title={`Answer key: planted defects (${ledger.length})`} aside={
      <Select label="Class" className="w-44" value={filter} onChange={(e) => setFilter(e.target.value)}>
        <option value="all">All classes</option><option value="bad">Bad</option><option value="anomaly">Anomaly</option><option value="boundary_valid">Boundary</option>
      </Select>}>
      <div className="max-h-96 overflow-auto">
        <table className="w-full min-w-[44rem] table-fixed text-left text-[13px] leading-5">
          <colgroup><col className="w-24" /><col className="w-20" /><col className="w-40" /><col /><col /><col className="w-40" /></colgroup>
          <caption className="sr-only">Anomaly ledger</caption>
          <thead className="sticky top-0 bg-surface text-xs uppercase text-muted"><tr><th className="py-1.5 pr-3 font-medium">Class</th><th className="pr-3 font-medium">Ledger</th><th className="pr-3 font-medium">Defect</th><th className="pr-3 font-medium">Where</th><th className="pr-3 font-medium">Original → injected</th><th className="font-medium">Expected check</th></tr></thead>
          <tbody>{rows.map((l) => (
            <tr key={l.ledger_id} className="border-t border-line/60 align-top">
              <td className="py-1.5 pr-3"><span className="inline-flex items-center gap-1" style={{ color: CLASSES[cls(l.case_class)].colorVar }}><ClassGlyph cls={cls(l.case_class)} size={11} />{CLASSES[cls(l.case_class)].label}</span></td>
              <td className="pr-3 font-mono text-xs">{l.ledger_id}</td><td className="break-words pr-3 text-xs">{l.defect_id}</td>
              <td className="break-all pr-3 font-mono text-xs">{l.entity}{l.field ? `.${l.field}` : ''} {l.record_ref}</td>
              <td className="break-all pr-3 font-mono text-xs">{l.original_value} → {l.injected_value}</td><td className="break-words font-mono text-xs">{l.expected_check}</td>
            </tr>))}
            {rows.length === 0 && <tr><td colSpan={6} className="py-4 text-center text-muted">No entries.</td></tr>}</tbody>
        </table>
      </div>
    </PanelCard>
  );
}

/** Web form: just-inside values that must pass, next to just-outside values that must fail. */
export function BoundaryPairs({ ledger }: { ledger: LedgerRow[] }) {
  const pairs = useMemo(() => {
    const m = new Map<string, { inside: LedgerRow[]; outside: LedgerRow[] }>();
    for (const l of ledger) {
      const c = cls(l.case_class);
      if (c === 'anomaly') continue;
      const k = `${l.entity}.${l.field}`;
      const e = m.get(k) ?? { inside: [], outside: [] };
      (c === 'boundary_valid' ? e.inside : e.outside).push(l);
      m.set(k, e);
    }
    return [...m.entries()];
  }, [ledger]);
  if (!pairs.length) return null;
  return (
    <PanelCard title="Boundary pairs">
      <p className="mb-2 text-xs text-muted">Each limit is tested from both sides. Just inside must pass, just outside must fail.</p>
      <table className="w-full min-w-[34rem] text-left text-sm">
        <caption className="sr-only">Boundary pairs per field</caption>
        <thead className="border-b border-line text-xs uppercase text-muted"><tr><th className="py-1.5 pr-3">Field</th><th className="pr-3"><span className="inline-flex items-center gap-1" style={{ color: CLASSES.boundary_valid.colorVar }}><ClassGlyph cls="boundary_valid" size={11} />Just inside (must pass)</span></th><th><span className="inline-flex items-center gap-1" style={{ color: CLASSES.bad.colorVar }}><ClassGlyph cls="bad" size={11} />Just outside (must fail)</span></th></tr></thead>
        <tbody>{pairs.map(([k, v]) => (
          <tr key={k} className="border-b border-line/60 align-top"><td className="py-1.5 pr-3 font-mono text-xs">{k}</td>
            <td className="pr-3 font-mono text-xs">{v.inside.map((l) => l.injected_value).join(', ') || '—'}</td>
            <td className="font-mono text-xs">{v.outside.map((l) => `${l.injected_value} (${l.expected_check})`).join(', ') || '—'}</td></tr>))}</tbody>
      </table>
    </PanelCard>
  );
}

/** Pipeline: the batches in arrival order with the findings that touch each one. */
export function BatchStrip({ run, mode }: { run: RunHandle; mode: ModeId }) {
  const q = useQuery({ queryKey: ['quality-report', run.runId], queryFn: () => api.getQualityReport(run, mode) });
  const findings = q.data?.batch_findings ?? [];
  const batches = useMemo(() => {
    const m = new Map<string, string[]>();
    for (const f of findings) { const k = f.ref; m.set(k, [...(m.get(k) ?? []), f.check]); }
    return [...m.entries()].slice(0, 48);
  }, [findings]);
  if (!findings.length) return null;
  return (
    <PanelCard title="Batch strip">
      <p className="mb-2 text-xs text-muted">Where the pipeline defects landed, by batch or checkpoint reference.</p>
      <ul className="flex flex-wrap gap-1.5" aria-label="Batches with findings">
        {batches.map(([ref, checks]) => (
          <li key={ref} className="rounded border border-line bg-surface-2 px-2 py-1 text-xs" title={checks.join(', ')}><span className="font-mono">{ref}</span><span className="ml-1 text-muted">{checks.length > 1 ? `${checks.length} findings` : checks[0]}</span></li>
        ))}
      </ul>
    </PanelCard>
  );
}

import { PanelCard } from '@/app/StepFrame';

export interface ReconcileRow {
  entity: string;
  requested: number;
  injected: number;
  /** null until an independent validation has actually run */
  detected: number | null;
  missed: number | null;
  unexplained: number | null;
}

const cell = (n: number | null) => (n === null ? <span className="text-muted" title="Independent validation has not run yet">not run</span> : n);

/** Entity | Requested | Injected | Detected | Shortfall | Missed | Unexplained. Shortfall = requested - injected. */
export function ReconcileTable({ rows, title = 'Requested versus injected', note, why }: { rows: ReconcileRow[]; title?: string; note?: string; why?: string[] }) {
  const sum = (f: (r: ReconcileRow) => number | null) => (rows.some((r) => f(r) === null) ? null : rows.reduce((n, r) => n + (f(r) ?? 0), 0));
  const short = (r: ReconcileRow) => Math.max(0, r.requested - r.injected);
  return (
    <PanelCard title={title}>
      <div className="overflow-x-auto">
        <table className="w-full min-w-[34rem] text-left text-sm">
          <caption className="sr-only">Requested, injected, detected, shortfall, missed and unexplained defect rows per entity</caption>
          <thead className="border-b border-line text-xs uppercase text-muted">
            <tr><th className="py-2 pr-3 font-medium">Entity</th>{['Requested', 'Injected', 'Detected', 'Shortfall', 'Missed', 'Unexplained'].map((h) => <th key={h} className="px-2 text-right font-medium">{h}</th>)}</tr>
          </thead>
          <tbody>
            {rows.map((r) => (
              <tr key={r.entity} className="border-b border-line/60">
                <td className="py-1.5 pr-3 font-mono text-xs">{r.entity}</td>
                <td className="px-2 text-right tabular-nums">{r.requested}</td>
                <td className="px-2 text-right tabular-nums">{r.injected}</td>
                <td className="px-2 text-right tabular-nums">{cell(r.detected)}</td>
                <td className={`px-2 text-right tabular-nums ${short(r) > 0 ? 'font-semibold text-warn' : ''}`}>{short(r)}</td>
                <td className="px-2 text-right tabular-nums">{cell(r.missed)}</td>
                <td className="px-2 text-right tabular-nums">{cell(r.unexplained)}</td>
              </tr>
            ))}
            <tr className="font-semibold">
              <td className="py-1.5 pr-3">Total</td>
              <td className="px-2 text-right tabular-nums">{sum((r) => r.requested)}</td>
              <td className="px-2 text-right tabular-nums">{sum((r) => r.injected)}</td>
              <td className="px-2 text-right tabular-nums">{cell(sum((r) => r.detected))}</td>
              <td className="px-2 text-right tabular-nums">{rows.reduce((n, r) => n + short(r), 0)}</td>
              <td className="px-2 text-right tabular-nums">{cell(sum((r) => r.missed))}</td>
              <td className="px-2 text-right tabular-nums">{cell(sum((r) => r.unexplained))}</td>
            </tr>
          </tbody>
        </table>
      </div>
      {note && <p className="mt-2 text-xs text-muted">{note}</p>}
      {why && why.length > 0 && (
        <div className="mt-3 rounded-lg border border-warn/40 bg-warn-bg p-3 text-[13px] text-warn" role="status">
          <strong>Why rows cannot be injected:</strong>
          <ul className="ml-4 mt-1 list-disc space-y-1">{why.map((w) => <li key={w}>{w}</li>)}</ul>
        </div>
      )}
    </PanelCard>
  );
}

import { useState } from 'react';
import { PanelCard } from '@/app/StepFrame';
import { Badge, Button, Checkbox, Input, Select, StatStrip, cx } from '@/components/ui';
import { IconApi, IconCheck, IconLock, IconPlus, IconTrash } from '@/components/icons';
import type { DeliveryTarget, ReplayCase, ReplayVerdict } from '@/lib/api';
import { useRowCap } from '@/components/useRowCap';
import { ActionBar, DeliveryProgress, useDelivery } from './shared';

const VERDICT: Record<ReplayVerdict, { label: string; tone: 'ok' | 'bad' | 'warn' }> = {
  pass: { label: 'Pass', tone: 'ok' },
  'accepted-bad': { label: 'Bad request accepted', tone: 'bad' },
  'rejected-good': { label: 'Good request refused', tone: 'bad' },
  'server-error': { label: 'Server error', tone: 'bad' },
  'other-status': { label: 'Different status', tone: 'warn' },
  'no-answer': { label: 'No answer', tone: 'bad' },
};

/** Step 9 for API payloads: replay every generated request against the user's API and compare the answers. */
export function ApiReplay() {
  const [baseUrl, setBaseUrl] = useState('http://localhost:8000');
  const [headers, setHeaders] = useState([{ name: 'Authorization', value: '' }]);
  const [timeoutMs, setTimeoutMs] = useState('10000');
  const [includeBatch, setIncludeBatch] = useState(true);
  const [verifyTls, setVerifyTls] = useState(true);
  const d = useDelivery();
  const target = (): DeliveryTarget => ({ kind: 'http', baseUrl: baseUrl.trim(), headers: headers.filter((h) => h.name.trim() && h.value), timeoutMs: Number(timeoutMs) || 10000, includeBatch, verifyTls });
  const setHeader = (i: number, patch: Partial<{ name: string; value: string }>) => setHeaders((hs) => hs.map((h, j) => (j === i ? { ...h, ...patch } : h)));

  return (
    <>
      <p className="max-w-3xl text-[15px] text-muted">Replay every generated request against your API and compare its answers with the expected outcomes. Bad requests should be refused with the right status, good ones accepted. Bodies are sent exactly as generated, malformed JSON included.</p>
      <PanelCard title="Your API">
        <Input label="Base URL" value={baseUrl} autoComplete="off" placeholder="https://staging.example.com" hint="Request paths such as /v1/bookings are added to it. Redirects are not followed." onChange={(e) => setBaseUrl(e.target.value)} />
        <fieldset className="mt-4">
          <legend className="mb-1.5 text-[13px] font-medium">Headers added to every request</legend>
          <div className="space-y-2">
            {headers.map((h, i) => (
              <div key={i} className="grid grid-cols-[minmax(0,1fr)_minmax(0,1.6fr)_2rem] items-end gap-2">
                <Input label={`Header ${i + 1} name`} className="[&_label]:sr-only" value={h.name} placeholder="Authorization" autoComplete="off" onChange={(e) => setHeader(i, { name: e.target.value })} />
                <Input label={`Header ${i + 1} value`} className="[&_label]:sr-only" type="password" value={h.value} placeholder="Bearer …" autoComplete="new-password" onChange={(e) => setHeader(i, { value: e.target.value })} />
                <Button size="sm" variant="ghost" className="!size-9 !px-0 text-faint hover:text-bad" aria-label={`Remove header ${i + 1}`} onClick={() => setHeaders((hs) => hs.filter((_, j) => j !== i))}><IconTrash size={15} /></Button>
              </div>
            ))}
          </div>
          <Button size="sm" variant="ghost" className="mt-2" onClick={() => setHeaders((hs) => [...hs, { name: '', value: '' }])}><IconPlus /> Add header</Button>
        </fieldset>
        <div className="mt-4 grid gap-3 sm:grid-cols-3 sm:items-end">
          <Input label="Timeout per request (ms)" type="number" min={1000} max={120000} value={timeoutMs} onChange={(e) => setTimeoutMs(e.target.value)} />
          <Checkbox label="Include batch requests" checked={includeBatch} onChange={(e) => setIncludeBatch(e.target.checked)} />
          <Checkbox label="Verify TLS certificates" checked={verifyTls} onChange={(e) => setVerifyTls(e.target.checked)} />
        </div>
        <ActionBar ready={/^https?:\/\/\S+/i.test(baseUrl.trim())} target={target} running={d.running} onCancel={() => void d.cancel()} onRun={() => d.run(target())}
          testLabel="Check API" actionLabel="Replay requests" actionIcon={<IconApi />} />
        <p className="mt-3 flex items-start gap-2 text-xs text-muted"><IconLock size={13} className="mt-px flex-none" />Header values are used for this replay only. They are not saved in the browser, in a configuration or on the server.</p>
      </PanelCard>

      <DeliveryProgress status={d.status} running={d.running} error={d.startError} unit="requests" />
      {d.finished?.state === 'succeeded' && d.finished.result?.kind === 'http' && <ReplayReport cases={d.finished.result.cases} counts={d.finished.result.counts} elapsedMs={d.finished.elapsedMs} base={d.finished.result.location} />}
    </>
  );
}

function ReplayReport({ cases, counts, elapsedMs, base }: { cases: ReplayCase[]; counts: Partial<Record<ReplayVerdict, number>>; elapsedMs: number; base: string }) {
  const [show, setShow] = useState<'problems' | 'all'>(cases.some((c) => c.verdict !== 'pass') ? 'problems' : 'all');
  const rows = show === 'all' ? cases : cases.filter((c) => c.verdict !== 'pass');
  const cap = useRowCap(rows.length, 9, undefined, [show]);
  const n = (v: ReplayVerdict) => counts[v] ?? 0;
  return (
    <>
      <StatStrip label="Replay summary" items={[
        { label: 'Passed', value: <>{n('pass')}<span className="text-[20px] text-muted"> / {cases.length}</span></>, note: `answered as expected · ${(elapsedMs / 1000).toFixed(1)} s`, tone: n('pass') === cases.length ? 'ok' : undefined },
        { label: 'Bad requests accepted', value: n('accepted-bad'), note: 'should have been refused', tone: n('accepted-bad') ? 'bad' : undefined },
        { label: 'Good requests refused', value: n('rejected-good'), note: 'should have been accepted', tone: n('rejected-good') ? 'bad' : undefined },
        { label: 'Other', value: n('server-error') + n('other-status') + n('no-answer'), note: `${n('server-error')} server errors · ${n('other-status')} different status · ${n('no-answer')} no answer`, tone: n('server-error') + n('no-answer') ? 'bad' : n('other-status') ? 'warn' : undefined },
      ]} />
      <PanelCard title={`Cases (${rows.length})`} aside={
        <Select label="Show" className="w-48 [&_label]:sr-only" value={show} onChange={(e) => setShow(e.target.value as 'problems' | 'all')}>
          <option value="problems">Only problems</option><option value="all">All cases</option>
        </Select>}>
        {rows.length === 0 ? <p className="flex items-center gap-2 text-sm text-ok"><IconCheck size={15} />Every case answered as expected by {base}.</p> : (
          <div ref={cap.box} style={cap.boxProps.style} className={cx('overflow-x-auto', cap.boxProps.className)}>
            <table className="w-full min-w-[46rem] text-left text-sm">
              <caption className="sr-only">Replayed requests: expected and actual status</caption>
              <thead className="sticky top-0 z-10 bg-surface text-xs text-muted shadow-[inset_0_-1px_0_var(--line)]">
                <tr><th className="py-1.5 pr-3 font-medium">Case</th><th className="pr-3 font-medium">Request</th><th className="pr-3 font-medium">Planted problem</th><th className="pr-3 text-right font-medium">Expected</th><th className="pr-3 text-right font-medium">Got</th><th className="font-medium">Result</th></tr>
              </thead>
              <tbody>{rows.map((c) => (
                <tr key={c.caseId} data-row className="border-b border-line/60 last:border-0" title={c.error ?? (c.response ? `Response: ${c.response}` : undefined)}>
                  <td className="py-1.5 pr-3"><span className="font-mono text-[12.5px]">{c.caseId}</span> <span className="text-xs text-faint">{c.class}</span></td>
                  <td className="max-w-[14rem] truncate pr-3 font-mono text-[12px] text-muted">{c.method} {c.path}</td>
                  <td className="max-w-[14rem] truncate pr-3 text-xs text-muted">{c.expectedErrors || (c.class === 'valid' ? 'none' : '—')}</td>
                  <td className="pr-3 text-right font-mono tabular-nums">{c.expected || '—'}</td>
                  <td className={cx('pr-3 text-right font-mono tabular-nums', c.verdict !== 'pass' && 'font-semibold text-bad')}>{c.actual ?? '—'}</td>
                  <td><Badge tone={VERDICT[c.verdict].tone}>{c.verdict === 'pass' ? <IconCheck size={12} /> : null}{VERDICT[c.verdict].label}</Badge></td>
                </tr>))}</tbody>
            </table>
          </div>
        )}
        {cap.capped && <p className="mt-2 text-right text-xs font-medium text-muted">Showing 9 of {rows.length} · scroll for more</p>}
        <p className="mt-2 text-xs text-muted">Hover a row for what your API answered. Expected statuses come from the run's answer key (<span className="font-mono">expected_validation_outcomes.csv</span>).</p>
      </PanelCard>
    </>
  );
}

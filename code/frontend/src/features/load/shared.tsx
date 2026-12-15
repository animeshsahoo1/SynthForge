import { useEffect, useState, type ReactNode } from 'react';
import { useMutation, useQuery } from '@tanstack/react-query';
import { Button, cx } from '@/components/ui';
import { IconAlert, IconCheck } from '@/components/icons';
import { api, toApiError, type DeliveryStatus, type DeliveryTarget } from '@/lib/api';
import { useDraft } from '@/state/draft';

/** Start a delivery of this run, then follow it until it ends (progress, result, cancel). */
export function useDelivery() {
  const { draft, dispatch } = useDraft();
  const [id, setId] = useState<string | null>(null);
  const start = useMutation({
    mutationFn: (target: DeliveryTarget) => api.startDelivery(draft.run!, target),
    onSuccess: (r) => setId(r.deliveryId),
  });
  const status = useQuery({
    queryKey: ['delivery', id],
    queryFn: () => api.getDelivery(id!),
    enabled: !!id,
    refetchInterval: (q) => (q.state.data && q.state.data.state !== 'running' ? false : 500),
  });
  const s = status.data;
  const running = start.isPending || (!!id && (!s || s.state === 'running'));
  const finished = s && s.state !== 'running' ? s : null;
  const doneAt = finished?.state === 'succeeded' ? finished.result?.location ?? '' : null;
  useEffect(() => {   // a finished delivery marks step 9 done for this run
    if (doneAt !== null && draft.run) dispatch({ type: 'setLoaded', loaded: { runId: draft.run.runId, where: doneAt } });
  }, [doneAt, draft.run, dispatch]);
  return {
    run: (t: DeliveryTarget) => { setId(null); start.mutate(t); },
    cancel: () => id && api.cancelDelivery(id),
    reset: () => { setId(null); start.reset(); },
    running, status: s, finished, startError: start.error ?? status.error,
  };
}

/** Test button, the main action, and the test's answer, in one row; errors below. */
export function ActionBar({ ready, testLabel, actionLabel, actionIcon, target, onRun, running, onCancel }: {
  ready: boolean; testLabel: string; actionLabel: string; actionIcon?: ReactNode; target: () => DeliveryTarget;
  onRun: () => void; running: boolean; onCancel: () => void;
}) {
  const test = useMutation({ mutationFn: () => api.testDelivery(target()) });
  return (
    <>
      <div className="mt-5 flex flex-wrap items-center gap-2 border-t border-line pt-4">
        <Button disabled={!ready || running} loading={test.isPending} onClick={() => test.mutate()}>{testLabel}</Button>
        {running ? <Button variant="danger" onClick={onCancel}>Cancel</Button>
          : <Button variant="primary" disabled={!ready} onClick={() => { test.reset(); onRun(); }}>{actionIcon}{actionLabel}</Button>}
        <span className="flex-1" />
        {test.isSuccess && <span className="inline-flex items-center gap-1.5 text-[13px] text-ok"><IconCheck size={14} />{test.data.message}</span>}
      </div>
      {test.isError && <p role="alert" className="mt-3 rounded-lg bg-bad-bg px-3 py-2 text-[13px] text-bad">{toApiError(test.error).message}</p>}
    </>
  );
}

/** Live progress while a delivery runs; the failure message when it fails. */
export function DeliveryProgress({ status, running, error, unit }: { status?: DeliveryStatus; running: boolean; error: unknown; unit: string }) {
  if (error) return <p role="alert" className="flex items-start gap-2 rounded-xl bg-bad-bg px-4 py-3 text-[13px] text-bad"><IconAlert size={15} className="mt-px flex-none" />{toApiError(error).message}</p>;
  if (status && status.state !== 'running' && status.state !== 'succeeded') {
    return <p role="alert" className={cx('flex items-start gap-2 rounded-xl px-4 py-3 text-[13px]', status.state === 'cancelled' ? 'bg-warn-bg text-warn' : 'bg-bad-bg text-bad')}><IconAlert size={15} className="mt-px flex-none" />{status.message ?? `Delivery ${status.state}.`} {status.done > 0 && `(${status.done} of ${status.total} ${unit} were already sent.)`}</p>;
  }
  if (!running) return null;
  const pct = status && status.total ? Math.round((status.done / status.total) * 100) : 0;
  return (
    <div className="sf-card p-4" role="status" aria-live="polite">
      <div className="flex items-baseline justify-between gap-3 text-[13px]">
        <span className="font-medium">Delivering…</span>
        <span className="font-mono text-xs text-muted">{status ? `${status.done.toLocaleString()} / ${status.total.toLocaleString()} ${unit} · ${(status.elapsedMs / 1000).toFixed(1)} s` : 'starting'}</span>
      </div>
      <div className="mt-2 h-2 overflow-hidden rounded-full bg-surface-3"><div className="sf-bar sf-running h-full w-full rounded-full bg-brand" style={{ transform: `scaleX(${Math.max(0.02, pct / 100)})` }} /></div>
    </div>
  );
}

export const bytes = (n: number) => (n < 1024 ? `${n} B` : n < 1024 * 1024 ? `${(n / 1024).toFixed(1)} KB` : `${(n / 1024 / 1024).toFixed(1)} MB`);

export function Segmented<T extends string>({ label, value, onChange, options, small }: { label: string; value: T; onChange: (v: T) => void; options: { id: T; label: string; icon?: ReactNode }[]; small?: boolean }) {
  return (
    <div role="group" aria-label={label} className="inline-flex gap-1 rounded-full bg-surface-3/80 p-1">
      {options.map((o) => (
        <button key={o.id} type="button" aria-pressed={value === o.id} onClick={() => onChange(o.id)}
          className={cx('inline-flex items-center gap-1.5 whitespace-nowrap rounded-full font-medium transition-[background-color,color,box-shadow] duration-150', small ? 'px-3 py-1 text-[12.5px]' : 'px-3.5 py-1.5 text-[13px]', value === o.id ? 'bg-surface text-ink shadow-sf-sm' : 'text-muted hover:text-ink')}>
          {o.icon}{o.label}
        </button>
      ))}
    </div>
  );
}

import { useEffect, useRef } from 'react';
import { useMutation, useQuery } from '@tanstack/react-query';
import { StepFrame, PanelCard } from '@/app/StepFrame';
import { Badge, Button, Card } from '@/components/ui';
import { ErrorState } from '@/components/feedback';
import { IconCheck } from '@/components/icons';
import { api, type RunStage } from '@/lib/api';
import { useDraft } from '@/state/draft';

const tone = (s: RunStage['state']) => ({ pending: 'text-muted', active: 'text-ink font-semibold', done: 'text-ok', failed: 'text-bad font-semibold' }[s]);
const mark = (s: RunStage['state']) => ({ pending: '○', active: '◐', done: '✓', failed: '✕' }[s]);

export function GeneratePage() {
  const { draft, dispatch } = useDraft();
  const run = draft.run;
  const start = useMutation({
    mutationFn: () => api.startRun({ mode: draft.mode!, schema: draft.schema!, scenario: draft.scenario! }),
    onSuccess: (h) => dispatch({ type: 'setRun', run: h }),
  });
  const cancel = useMutation({ mutationFn: () => api.cancelRun(run!), onSuccess: () => status.refetch() });
  const status = useQuery({
    queryKey: ['run-status', run?.runId],
    queryFn: () => api.getRunStatus(run!),
    enabled: !!run,
    refetchInterval: (q) => (q.state.data && q.state.data.state !== 'running' ? false : 500),
  });
  const s = status.data;
  const marked = useRef(false);
  useEffect(() => {
    if (s?.state === 'succeeded' && !draft.runDone && !marked.current) { marked.current = true; dispatch({ type: 'runDone', value: true }); }
    if (s?.state !== 'succeeded') marked.current = false;
  }, [s?.state, draft.runDone, dispatch]);

  const running = s?.state === 'running';
  const pct = Math.round((s?.progress ?? 0) * 100);
  const total = Object.values(draft.scenario!.volume).reduce((a, b) => a + b, 0);

  return (
    <StepFrame id="generate" nextLabel="View results" proceed={{ ok: s?.state === 'succeeded', reasons: !run ? ['Start the generation.'] : running ? ['Generation is still running.'] : s?.state === 'failed' ? ['The run failed. Start it again.'] : s?.state === 'cancelled' ? ['The run was cancelled. Start it again.'] : ['Waiting for the run status.'] }}>
      <Card className="space-y-3">
        <div className="flex flex-wrap items-center gap-3">
          <div className="min-w-0 flex-1">
            <h2 className="font-semibold">{run ? `Run ${run.runId}` : 'Ready to generate'}</h2>
            <p className="text-[13px] text-muted">{total.toLocaleString()} rows across {Object.keys(draft.scenario!.volume).length} entities · seed {draft.scenario!.seed} · {draft.scenario!.formats.join(', ')}</p>
          </div>
          {s?.simulated && <Badge tone="warn">Simulated progress (fixture mode)</Badge>}
          {!running && <Button variant="primary" loading={start.isPending} onClick={() => { dispatch({ type: 'runDone', value: false }); start.mutate(); }}>{run ? 'Run again' : 'Start generation'}</Button>}
          {running && <Button onClick={() => cancel.mutate()} loading={cancel.isPending}>Cancel</Button>}
        </div>
        {start.isError && <ErrorState error={start.error} onRetry={() => start.mutate()} />}
        {status.isError && <ErrorState error={status.error} onRetry={() => status.refetch()} />}
        {s && (
          <>
            <div role="progressbar" aria-label="Generation progress" aria-valuemin={0} aria-valuemax={100} aria-valuenow={pct} className="h-3 overflow-hidden rounded-full bg-surface-2">
              <div className="h-full rounded-full bg-brand transition-[width]" style={{ width: `${pct}%` }} />
            </div>
            <p id="run-status" aria-live="polite" role="status" className="text-sm">
              {s.state === 'running' && `${pct}% · ${s.rowsDone.toLocaleString()} of ${s.rowsTotal.toLocaleString()} rows · ${(s.elapsedMs / 1000).toFixed(1)} s`}
              {s.state === 'succeeded' && <span className="inline-flex items-center gap-1 text-ok"><IconCheck size={14} /> Finished in {(s.elapsedMs / 1000).toFixed(1)} s.</span>}
              {s.state === 'failed' && <span className="text-bad">Failed: {s.message ?? 'unknown error'}</span>}
              {s.state === 'cancelled' && <span className="text-warn">Cancelled.</span>}
            </p>
            <ol aria-label="Stages" className="grid gap-1 sm:grid-cols-5">
              {s.stages.map((st) => <li key={st.id} className={`rounded border border-line px-2 py-1.5 text-sm ${tone(st.state)}`}><span aria-hidden>{mark(st.state)} </span>{st.label}<span className="sr-only"> ({st.state})</span></li>)}
            </ol>
          </>
        )}
      </Card>
      {!run && <PanelCard title="Before you start"><ul className="list-disc pl-5 text-sm text-muted"><li>Everything generated is fictional.</li><li>The same configuration and seed always produce the same files.</li><li>Changing the schema or scenario discards the current run.</li></ul></PanelCard>}
    </StepFrame>
  );
}

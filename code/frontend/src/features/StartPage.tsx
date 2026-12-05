import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { Button, Card, Dialog, Skeleton } from '@/components/ui';
import { ErrorState } from '@/components/feedback';
import { IconApi, IconDatabase, IconForm, IconStream } from '@/components/icons';
import { StepFrame } from '@/app/StepFrame';
import { api, type ModeId, type ModeInfo } from '@/lib/api';
import { useDraft } from '@/state/draft';
import { ConfigsPanel } from './configs/ConfigsPanel';
import { LargeSample } from './LargeSample';

const ICON: Record<ModeId, React.ReactNode> = { etl: <IconDatabase size={22} />, pipeline: <IconStream size={22} />, api: <IconApi size={22} />, form: <IconForm size={22} /> };

export function StartPage() {
  const { draft, dispatch } = useDraft();
  const modes = useQuery({ queryKey: ['modes'], queryFn: () => api.listModes() });
  const [pending, setPending] = useState<ModeId | null>(null);
  const hasWork = !!draft.schema;
  const choose = (m: ModeInfo) => (hasWork && draft.mode !== m.id ? setPending(m.id) : dispatch({ type: 'setMode', mode: m.id }));
  return (
    <StepFrame id="start" nextLabel="Continue to Schema">
      <Card>
        <h2 className="font-semibold">What do you need to test?</h2>
        <p className="mt-1 text-muted">Pick the kind of test data to produce. You can design or import any schema in the next step; the mode decides which controls and checks apply.</p>
      </Card>
      {modes.isPending && <div className="grid gap-4 sm:grid-cols-2"><Skeleton className="h-40" /><Skeleton className="h-40" /><Skeleton className="h-40" /><Skeleton className="h-40" /></div>}
      {modes.isError && <ErrorState error={modes.error} onRetry={() => modes.refetch()} />}
      {modes.data && (
        <div role="radiogroup" aria-label="Generation mode" className="grid gap-3 sm:grid-cols-2">
          {modes.data.map((m) => {
            const on = draft.mode === m.id;
            return (
              <button key={m.id} type="button" role="radio" aria-checked={on} onClick={() => choose(m)}
                className={`sf-glow group flex h-full flex-col rounded-xl border p-5 text-left transition-all hover:-translate-y-0.5 ${on ? 'border-primary bg-surface ring-2 ring-primary' : 'border-line bg-surface hover:border-primary/40'}`}>
                <span className="flex items-start justify-between">
                  <span className="grid size-11 place-items-center rounded-xl border border-line bg-surface-2 text-brand">{ICON[m.id]}</span>
                  <span aria-hidden className={`rounded-full border px-2 py-0.5 text-xs font-medium ${on ? 'border-primary bg-primary text-primary-ink' : 'border-line text-muted'}`}>{on ? 'Selected' : 'Select'}</span>
                </span>
                <span className="mt-4 block text-lg font-semibold">{m.title}</span>
                <span className="mt-0.5 block text-[13px] font-medium text-brand">{m.tagline}</span>
                <span className="mt-2 block flex-1 text-sm text-muted">{m.description}</span>
                <ul className="mt-4 flex flex-wrap gap-1.5">{m.outputs.map((o) => <li key={o} className="rounded-full border border-line bg-surface-2 px-2 py-0.5 text-xs">{o}</li>)}</ul>
              </button>
            );
          })}
        </div>
      )}
      {draft.mode && api.source === 'live' && <LargeSample mode={draft.mode} />}
      <ConfigsPanel />
      <Dialog open={!!pending} onClose={() => setPending(null)} title="Change mode?" footer={<><Button onClick={() => setPending(null)}>Keep current mode</Button><Button variant="danger" onClick={() => { dispatch({ type: 'setMode', mode: pending! }); setPending(null); }}>Change and reset</Button></>}>
        Your schema, scenario and run belong to the current mode. Changing the mode clears them.
      </Dialog>
    </StepFrame>
  );
}

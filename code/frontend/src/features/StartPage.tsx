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
      {modes.isPending && <div className="grid gap-3 sm:grid-cols-2"><Skeleton className="h-40" /><Skeleton className="h-40" /><Skeleton className="h-40" /><Skeleton className="h-40" /></div>}
      {modes.isError && <ErrorState error={modes.error} onRetry={() => modes.refetch()} />}
      {modes.data && (
        <div role="radiogroup" aria-label="Generation mode" className="grid gap-3 sm:grid-cols-2">
          {modes.data.map((m) => {
            const on = draft.mode === m.id;
            return (
              <button key={m.id} type="button" role="radio" aria-checked={on} onClick={() => choose(m)}
                className={`rounded-lg border p-4 text-left transition-colors ${on ? 'border-primary bg-surface-2 ring-2 ring-primary' : 'border-line bg-surface hover:bg-surface-2'}`}>
                <span className="flex items-center gap-3"><span className="text-brand">{ICON[m.id]}</span><span className="text-lg font-semibold">{m.title}</span></span>
                <span className="mt-1 block text-[13px] font-medium text-muted">{m.tagline}</span>
                <span className="mt-2 block text-sm">{m.description}</span>
                <ul className="mt-3 list-disc pl-5 text-[13px] text-muted">{m.outputs.map((o) => <li key={o}>{o}</li>)}</ul>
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

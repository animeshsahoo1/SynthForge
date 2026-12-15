import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { Button, Dialog, Skeleton } from '@/components/ui';
import { ErrorState } from '@/components/feedback';
import { IconApi, IconDatabase, IconForm, IconStream } from '@/components/icons';
import { StepFrame } from '@/app/StepFrame';
import { api, type ModeId, type ModeInfo } from '@/lib/api';
import { useDraft } from '@/state/draft';
import { ConfigsPanel } from './configs/ConfigsPanel';
import { LargeSample } from './LargeSample';

const ICON: Record<ModeId, React.ReactNode> = { etl: <IconDatabase size={18} />, pipeline: <IconStream size={18} />, api: <IconApi size={18} />, form: <IconForm size={18} /> };

export function StartPage() {
  const { draft, dispatch } = useDraft();
  const modes = useQuery({ queryKey: ['modes'], queryFn: () => api.listModes() });
  const [pending, setPending] = useState<ModeId | null>(null);
  const hasWork = !!draft.schema;
  const choose = (m: ModeInfo) => (hasWork && draft.mode !== m.id ? setPending(m.id) : dispatch({ type: 'setMode', mode: m.id }));
  return (
    <StepFrame id="start" nextLabel="Continue to Schema">
      <div className="flex items-end justify-between gap-4">
        <h2 className="sf-display text-[24px] leading-none">Choose a mode</h2>
        <p className="hidden text-[13px] text-muted sm:block">Four ways to use the same engine</p>
      </div>
      {modes.isPending && <div className="grid gap-3 sm:grid-cols-2"><Skeleton className="h-40 rounded-[18px]" /><Skeleton className="h-40 rounded-[18px]" /><Skeleton className="h-40 rounded-[18px]" /><Skeleton className="h-40 rounded-[18px]" /></div>}
      {modes.isError && <ErrorState error={modes.error} onRetry={() => modes.refetch()} />}
      {modes.data && (
        <div role="radiogroup" aria-label="Generation mode" className="grid gap-3 sm:grid-cols-2">
          {modes.data.map((m, i) => {
            const on = draft.mode === m.id;
            return (
              <button key={m.id} type="button" role="radio" aria-checked={on} onClick={() => choose(m)}
                className={`sf-btn group relative flex h-full flex-col overflow-hidden rounded-[16px] p-4 text-left ${on ? 'bg-primary text-primary-ink shadow-[0_18px_40px_-18px_rgb(20_15_40/.55)]' : 'sf-card sf-hover'}`}>
                <span className="flex items-center gap-3">
                  <span className={`grid size-9 flex-none place-items-center rounded-xl transition-colors duration-150 ${on ? 'bg-brand text-primary-ink' : 'bg-surface-3 text-ink'}`}>{ICON[m.id]}</span>
                  <span className="min-w-0 flex-1">
                    <span className="sf-display block text-[22px] leading-none">{m.title}</span>
                    <span className={`mt-1 block truncate text-[12.5px] font-medium ${on ? 'text-primary-ink/75' : 'text-muted'}`}>{m.tagline}</span>
                  </span>
                  <span className={`flex flex-none items-center gap-2 font-mono text-[11px] ${on ? 'text-primary-ink/70' : 'text-faint'}`}>
                    {on ? 'Selected' : String(i + 1).padStart(2, '0')}
                    <span aria-hidden className={`grid size-[18px] place-items-center rounded-full border transition-colors duration-150 ${on ? 'border-brand bg-brand' : 'border-line-strong group-hover:border-faint'}`}>
                      <span className={`size-1.5 rounded-full bg-primary-ink transition-transform duration-150 ${on ? 'scale-100' : 'scale-0'}`} />
                    </span>
                  </span>
                </span>
                <span className={`mt-2.5 block flex-1 text-[13px] leading-snug ${on ? 'text-primary-ink/70' : 'text-muted'}`}>{m.description}</span>
                <ul className="mt-3 flex flex-wrap gap-1.5">{m.outputs.map((o) => <li key={o} className={`rounded-full px-2 py-0.5 font-mono text-[11px] ${on ? 'bg-primary-ink/12 text-primary-ink/85' : 'bg-surface-3 text-muted'}`}>{o}</li>)}</ul>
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

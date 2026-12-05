import type { ReactNode } from 'react';
import { ApiError, toApiError } from '@/lib/api';
import { Button, Card, cx } from './ui';
import { IconAlert, IconDatabase, IconFile, IconInfo, IconLock } from './icons';

const COPY: Record<string, { title: string; advice: string }> = {
  network: { title: 'Cannot reach the server', advice: 'Check that the backend is running, then retry.' },
  server: { title: 'The server reported an error', advice: 'Retry in a moment. If it keeps failing, share the message below with the backend owner.' },
  validation: { title: 'Some inputs are not valid', advice: 'Fix the highlighted inputs and try again.' },
  privacy: { title: 'Upload blocked by the privacy gate', advice: 'Only fictional definitions are accepted: schemas, configs and data dictionaries.' },
  'not-found': { title: 'Not found', advice: 'The requested item does not exist (any more).' },
  unknown: { title: 'Something went wrong', advice: 'Retry. If the problem persists, report it with the message below.' },
};

export function ErrorState({ error, onRetry, className }: { error: unknown; onRetry?: () => void; className?: string }) {
  const e: ApiError = toApiError(error);
  const c = COPY[e.kind] ?? COPY.unknown!;
  return (
    <Card role="alert" className={cx('border-bad/50', className)}>
      <div className="flex items-start gap-3">
        <span className="mt-0.5 text-bad">{e.kind === 'privacy' ? <IconLock size={20} /> : <IconAlert size={20} />}</span>
        <div className="min-w-0 flex-1">
          <h3 className="font-semibold">{c.title}</h3>
          <p className="mt-1 text-muted">{c.advice}</p>
          <p className="mt-2 break-words rounded bg-surface-2 p-2 font-mono text-xs">{e.message}</p>
          {onRetry && <Button className="mt-3" size="sm" onClick={onRetry}>Retry</Button>}
        </div>
      </div>
    </Card>
  );
}

/** Empty state: three icon tiles that fan out on hover, dashed container, optional action. Structure adapted from the 21st.dev "Empty State" by serafimcloud (https://21st.dev/@serafimcloud/components/empty-state). */
export function EmptyState({ title, children, action }: { title: string; children?: ReactNode; action?: ReactNode }) {
  const tile = 'grid size-11 place-items-center rounded-xl bg-surface text-muted shadow-md ring-1 ring-line transition duration-300 group-hover:duration-150';
  return (
    <div className="group grid place-items-center rounded-xl border-2 border-dashed border-line px-4 py-10 text-center transition-colors hover:bg-surface-2/60">
      <div className="isolate flex justify-center" aria-hidden>
        <span className={`${tile} relative left-2 top-1.5 -rotate-6 group-hover:-translate-x-4 group-hover:-rotate-12`}><IconFile size={20} /></span>
        <span className={`${tile} relative z-10 group-hover:-translate-y-0.5`}><IconDatabase size={20} /></span>
        <span className={`${tile} relative right-2 top-1.5 rotate-6 group-hover:translate-x-4 group-hover:rotate-12`}><IconInfo size={20} /></span>
      </div>
      <h3 className="mt-5 font-semibold">{title}</h3>
      {children && <div className="mt-1 max-w-md text-muted">{children}</div>}
      {action && <div className="mt-3">{action}</div>}
    </div>
  );
}

/** Persistent honesty banner: tells the user which data they are looking at. */
export function SourceBanner({ source }: { source: 'fixture' | 'live' }) {
  if (source === 'live') return null;
  return (
    <div role="note" className="border-b border-warn/40 bg-warn-bg px-4 py-1.5 text-xs text-warn">
      <strong>Fixture data.</strong> Temporary organizer sample data, not live backend output. Nothing here is generated or validated by SynthForge yet.
    </div>
  );
}

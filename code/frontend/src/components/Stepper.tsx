import { STEPS, type StepId } from '@/lib/journey';
import { cx } from './ui';
import { IconCheck, IconLock } from './icons';

export type StepStatus = 'complete' | 'current' | 'available' | 'blocked' | 'error';

export interface StepperProps {
  current: StepId;
  status: Record<StepId, StepStatus>;
  /** why a blocked step is blocked (shown as title and read by screen readers) */
  blockedReason?: Partial<Record<StepId, string>>;
  onNavigate: (id: StepId) => void;
}

/** Persistent eight-step progress indicator. Wide screens: full list. Narrow: "Step n of 8" + bar. */
export function Stepper({ current, status, blockedReason, onNavigate }: StepperProps) {
  const cur = STEPS.find((s) => s.id === current)!;
  return (
    <nav aria-label="Journey progress" className="border-b border-line bg-surface">
      <div className="px-3 py-2 lg:hidden">
        <p className="text-sm font-medium">Step {cur.n} of {STEPS.length}: {cur.label}</p>
        <div className="mt-1.5 h-1.5 overflow-hidden rounded bg-surface-2" role="progressbar" aria-valuemin={1} aria-valuemax={STEPS.length} aria-valuenow={cur.n} aria-label="Journey step">
          <div className="h-full bg-brand" style={{ width: `${(cur.n / STEPS.length) * 100}%` }} />
        </div>
      </div>
      <ol className="hidden items-stretch lg:flex">
        {STEPS.map((s, i) => {
          const st = status[s.id];
          const blocked = st === 'blocked';
          const reason = blockedReason?.[s.id];
          return (
            <li key={s.id} className="relative min-w-0 flex-1">
              <button
                type="button"
                onClick={() => !blocked && onNavigate(s.id)}
                aria-current={s.id === current ? 'step' : undefined}
                aria-disabled={blocked || undefined}
                title={blocked ? reason ?? 'Complete the earlier steps first' : s.summary}
                className={cx('flex w-full items-center gap-2 px-3 py-2.5 text-left', blocked ? 'cursor-not-allowed text-muted' : 'hover:bg-surface-2', s.id === current && 'border-b-2 border-brand')}
              >
                <span className={cx('grid size-6 flex-none place-items-center rounded-full border text-xs font-semibold',
                  st === 'complete' && 'border-ok bg-ok text-white',
                  st === 'current' && 'border-primary bg-primary text-primary-ink',
                  st === 'error' && 'border-bad bg-bad-bg text-bad',
                  (st === 'available' || st === 'blocked') && 'border-line text-muted')}>
                  {st === 'complete' ? <IconCheck size={13} /> : blocked ? <IconLock size={12} /> : s.n}
                </span>
                <span className="min-w-0">
                  <span className="block truncate text-[13px] font-medium">{s.label}</span>
                  <span className="sr-only">{st === 'complete' ? ', completed' : blocked ? `, locked${reason ? `: ${reason}` : ''}` : st === 'error' ? ', needs attention' : ''}</span>
                </span>
              </button>
              {i < STEPS.length - 1 && <span aria-hidden className="pointer-events-none absolute right-0 top-1/2 h-5 -translate-y-1/2 border-r border-line" />}
            </li>
          );
        })}
      </ol>
    </nav>
  );
}

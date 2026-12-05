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
    <nav aria-label="Journey progress" className="border-b border-line bg-surface/80 backdrop-blur">
      <div className="mx-auto max-w-6xl px-4 py-2 lg:hidden">
        <p className="text-sm font-medium">Step {cur.n} of {STEPS.length}: {cur.label}</p>
        <div className="mt-1.5 h-1.5 overflow-hidden rounded bg-surface-2" role="progressbar" aria-valuemin={1} aria-valuemax={STEPS.length} aria-valuenow={cur.n} aria-label="Journey step">
          <div className="h-full bg-brand" style={{ width: `${(cur.n / STEPS.length) * 100}%` }} />
        </div>
      </div>
      <ol className="mx-auto hidden max-w-6xl items-start px-4 py-3 lg:flex">
        {STEPS.map((s, i) => {
          const st = status[s.id];
          const blocked = st === 'blocked';
          const reason = blockedReason?.[s.id];
          const last = i === STEPS.length - 1;
          return (
            <li key={s.id} className={cx('relative min-w-0', last ? 'flex-none' : 'flex-1')}>
              <button
                type="button"
                onClick={() => !blocked && onNavigate(s.id)}
                aria-current={s.id === current ? 'step' : undefined}
                aria-disabled={blocked || undefined}
                title={blocked ? reason ?? 'Complete the earlier steps first' : s.summary}
                className={cx('group block w-full rounded-md text-left outline-offset-4', blocked ? 'cursor-not-allowed' : 'cursor-pointer')}
              >
                <span className="flex items-center">
                  <span className={cx('grid size-7 flex-none place-items-center rounded-full border text-xs font-semibold transition-colors',
                    st === 'complete' && 'border-ok bg-ok text-white',
                    st === 'current' && 'border-primary bg-primary text-primary-ink ring-4 ring-brand/25',
                    st === 'error' && 'border-bad bg-bad-bg text-bad',
                    st === 'available' && 'border-ink-muted bg-surface text-ink group-hover:bg-surface-2',
                    blocked && 'border-line bg-surface text-muted')}>
                    {st === 'complete' ? <IconCheck size={14} /> : st === 'error' ? '!' : blocked ? <IconLock size={12} /> : s.n}
                  </span>
                  {!last && <span aria-hidden className="mx-2 h-0.5 flex-1 overflow-hidden rounded bg-line"><span className={cx('block h-full origin-left bg-ok transition-transform duration-300', st === 'complete' ? 'scale-x-100' : 'scale-x-0')} /></span>}
                </span>
                <span className={cx('mt-1.5 block truncate pr-2 text-[13px] font-medium', blocked && 'text-muted', s.id === current && 'text-ink')}>{s.label}</span>
                <span className="sr-only">{st === 'complete' ? ', completed' : blocked ? `, locked${reason ? `: ${reason}` : ''}` : st === 'error' ? ', needs attention' : ''}</span>
              </button>
            </li>
          );
        })}
      </ol>
    </nav>
  );
}

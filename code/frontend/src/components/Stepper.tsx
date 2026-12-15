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

/**
 * The journey, drawn as a vertical timeline in the console rail on wide screens: a marker per step
 * (check = done, number = here or ahead, lock = not yet reachable) joined by a line that fills as you go.
 * Narrow screens get "Step n of 8" and a bar. State is never colour alone: glyphs plus screen-reader text.
 */
export function Stepper({ current, status, blockedReason, onNavigate }: StepperProps) {
  const cur = STEPS.find((s) => s.id === current)!;
  const done = STEPS.filter((s) => status[s.id] === 'complete').length;
  return (
    <nav aria-label="Journey progress" className="min-h-0">
      <div className="lg:hidden">
        <p className="flex items-baseline justify-between gap-3 text-sm font-medium">
          <span>Step {cur.n} of {STEPS.length}: {cur.label}</span>
          <span className="font-mono text-xs font-normal text-muted">{done}/{STEPS.length} done</span>
        </p>
        <div className="mt-2 h-1 overflow-hidden rounded-full bg-surface-3" role="progressbar" aria-valuemin={1} aria-valuemax={STEPS.length} aria-valuenow={cur.n} aria-label="Journey step">
          <div className="sf-bar h-full w-full rounded-full bg-brand" style={{ transform: `scaleX(${cur.n / STEPS.length})` }} />
        </div>
      </div>
      <p className="sf-eyebrow mb-3 hidden px-3 lg:block">Journey <span className="text-faint">· {done}/{STEPS.length} done</span></p>
      <ol className="relative hidden lg:block">
        {STEPS.map((s, i) => {
          const st = status[s.id];
          const blocked = st === 'blocked';
          const here = s.id === current;
          const reason = blockedReason?.[s.id];
          const last = i === STEPS.length - 1;
          return (
            <li key={s.id} className="relative">
              {!last && (
                <span aria-hidden className="absolute left-[24.5px] top-[36px] h-[calc(100%-26px)] w-px overflow-hidden bg-line-strong/70">
                  <span className={cx('sf-seg block h-full w-full bg-brand', st === 'complete' ? 'scale-y-100' : 'scale-y-0')} style={{ transformOrigin: 'top' }} />
                </span>
              )}
              <button
                type="button"
                onClick={() => !blocked && onNavigate(s.id)}
                aria-current={here ? 'step' : undefined}
                aria-disabled={blocked || undefined}
                title={blocked ? reason ?? 'Complete the earlier steps first' : s.summary}
                className={cx('sf-btn group relative flex w-full items-start gap-3 rounded-xl px-3 py-1.5 text-left',
                  here ? 'bg-surface-3/80 shadow-[inset_0_0_0_1px_var(--line-strong)]' : blocked ? 'cursor-not-allowed' : 'cursor-pointer hover:bg-surface-2')}
              >
                <span className={cx('relative z-10 mt-0.5 grid size-[26px] flex-none place-items-center rounded-full font-mono text-[11px] font-semibold transition-colors duration-150',
                  here && 'bg-brand text-primary-ink shadow-[0_0_0_4px_color-mix(in_srgb,var(--brand)_22%,transparent)]',
                  !here && st === 'complete' && 'bg-primary text-primary-ink',
                  st === 'error' && 'bg-bad-bg text-bad ring-1 ring-bad/40',
                  !here && st === 'available' && 'bg-bg text-muted ring-1 ring-line-strong group-hover:text-ink',
                  blocked && 'bg-bg text-faint ring-1 ring-line')}>
                  {here ? s.n : st === 'complete' ? <IconCheck size={12} strokeWidth={3} /> : st === 'error' ? '!' : blocked ? <IconLock size={11} /> : s.n}
                </span>
                <span className="min-w-0 flex-1 pt-px">
                  <span className={cx('block truncate text-[13.5px] font-medium', here || st === 'complete' ? 'text-ink' : blocked ? 'text-faint' : 'text-muted group-hover:text-ink')}>{s.label}</span>
                  <span aria-hidden className={cx('block truncate text-[12px]', here ? 'text-muted' : 'text-faint')}>{s.summary}</span>
                </span>
                <span className="sr-only">{st === 'complete' ? ', completed' : blocked ? `, locked${reason ? `: ${reason}` : ''}` : st === 'error' ? ', needs attention' : ''}</span>
              </button>
            </li>
          );
        })}
      </ol>
    </nav>
  );
}

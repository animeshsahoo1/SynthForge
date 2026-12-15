import { useState, type ReactNode } from 'react';
import { useNavigate } from 'react-router-dom';
import { Button, Card } from '@/components/ui';
import { IconArrowLeft, IconArrowRight } from '@/components/icons';
import { FEEDBACK_EDGES, STEPS, stepById, type StepId } from '@/lib/journey';
import { stepCheck, useDraft, type StepCheck } from '@/state/draft';

export interface StepFrameProps {
  id: StepId;
  children: ReactNode;
  /** overrides the default validity check for the Next button */
  proceed?: StepCheck;
  nextLabel?: string;
  /** runs before navigating forward (e.g. confirm a preview); may return false to cancel */
  onNext?: () => boolean | void | Promise<boolean | void>;
  hideNext?: boolean;
  actions?: ReactNode;
}

/** Common page chrome: heading, content, and the Back / feedback / Next footer. */
export function StepFrame({ id, children, proceed, nextLabel, onNext, hideNext, actions }: StepFrameProps) {
  const nav = useNavigate();
  const { draft } = useDraft();
  const step = stepById(id);
  const prev = STEPS[step.n - 2];
  const next = STEPS[step.n];
  const check = proceed ?? stepCheck(id, draft);
  const feedback = FEEDBACK_EDGES.filter((e) => e.from === id);
  const [busy, setBusy] = useState(false);
  const go = async () => {
    setBusy(true);
    try {
      if ((await onNext?.()) === false) return;
      if (next) nav(next.path);
    } finally { setBusy(false); }
  };
  const num = String(step.n).padStart(2, '0');
  return (
    <div className="mx-auto flex w-full max-w-6xl flex-1 flex-col px-5 pt-5 sm:px-8 sm:pt-7 lg:px-10">
      <header className="relative mb-5 flex items-end justify-between gap-6 border-b border-line pb-4">
        <div className="min-w-0">
          <p className="sf-eyebrow">
            <span className="text-brand">Step {num}</span><span className="text-faint"> / {String(STEPS.length).padStart(2, '0')}</span>
            <span className="sr-only">Step {step.n} of {STEPS.length}</span>
          </p>
          <div className="mt-1.5 flex flex-wrap items-baseline gap-x-4 gap-y-1">
            <h1 className="text-[34px] leading-none sm:text-[40px]" tabIndex={-1} id="step-heading">{step.label}</h1>
            <p className="text-[15px] text-muted">{step.summary}</p>
          </div>
        </div>
        <span aria-hidden className="sf-display sf-outline-num pointer-events-none -mb-1.5 hidden select-none text-[64px] leading-[0.8] sm:block">{num}</span>
      </header>
      <div className="flex-1 space-y-4">{children}</div>
      <footer className="sf-actionbar relative bottom-0 z-20 -mx-5 mt-6 border-t border-line px-5 py-2.5 sm:sticky sm:-mx-8 sm:px-8 lg:-mx-10 lg:px-10">
        {!check.ok && !hideNext && (
          <div id="next-reasons" role="status" className="mb-2.5 flex items-start gap-2 text-[13px] text-warn">
            <span aria-hidden className="mt-[6px] inline-block size-1.5 flex-none rotate-45 bg-warn-fill" />
            <div><strong className="font-semibold">To continue:</strong>{' '}
            <ul className="inline">{check.reasons.map((r, i) => <li key={r} className="inline">{i > 0 && <span aria-hidden className="text-faint"> · </span>}{r}</li>)}</ul></div>
          </div>
        )}
        <div className="flex flex-wrap items-center gap-2">
          {prev && <Button onClick={() => nav(prev.path)}><IconArrowLeft /> {feedback.find((f) => f.to === prev.id)?.label ?? `Back to ${prev.label}`}</Button>}
          {feedback.filter((f) => f.to !== prev?.id).map((f) => (
            <Button key={f.to} onClick={() => nav(stepById(f.to).path)}><IconArrowLeft /> {f.label}</Button>
          ))}
          {actions}
          <span className="flex-1" />
          {next && !hideNext && (
            <Button variant="primary" disabled={!check.ok} loading={busy} onClick={go} aria-describedby={check.ok ? undefined : 'next-reasons'}>
              {nextLabel ?? `Continue to ${next.label}`} <IconArrowRight />
            </Button>
          )}
        </div>
      </footer>
    </div>
  );
}

export function PanelCard({ title, children, aside }: { title: string; children: ReactNode; aside?: ReactNode }) {
  return (
    <Card className="p-0">
      <div className="flex min-h-11 flex-wrap items-center justify-between gap-x-4 gap-y-1.5 border-b border-line px-4 py-2 sm:px-5"><h2 className="text-[14px] font-semibold tracking-tight">{title}</h2>{aside}</div>
      <div className="p-4 sm:p-5">{children}</div>
    </Card>
  );
}

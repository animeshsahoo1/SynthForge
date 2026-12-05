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
  return (
    <div className="mx-auto w-full max-w-6xl px-4 py-5">
      <header className="mb-6">
        <p className="inline-flex items-center gap-2 rounded-full border border-line bg-surface px-2.5 py-0.5 text-xs font-medium text-muted">
          <span className="size-1.5 rounded-full bg-brand" aria-hidden />Step {step.n} of {STEPS.length}
        </p>
        <h1 className="mt-2 text-3xl font-semibold tracking-tight" tabIndex={-1} id="step-heading">{step.label}</h1>
        <p className="mt-1 max-w-2xl text-muted">{step.summary}</p>
      </header>
      <div className="space-y-4">{children}</div>
      <footer className="mt-8 border-t border-line pt-4">
        {!check.ok && !hideNext && (
          <div id="next-reasons" role="status" className="mb-3 rounded-md border border-warn/40 bg-warn-bg px-3 py-2 text-[13px] text-warn">
            <strong>To continue:</strong>
            <ul className="ml-4 list-disc">{check.reasons.map((r) => <li key={r}>{r}</li>)}</ul>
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
    <Card>
      <div className="mb-3 flex items-center justify-between gap-2"><h2 className="font-semibold">{title}</h2>{aside}</div>
      {children}
    </Card>
  );
}

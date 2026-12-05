import { useEffect, useState } from 'react';
import { Link, Navigate, Outlet, useLocation, useNavigate } from 'react-router-dom';
import { Badge, Button, Card, Dialog } from '@/components/ui';
import { SourceBanner } from '@/components/feedback';
import { Stepper, type StepStatus } from '@/components/Stepper';
import { IconMoon, IconShield, IconSun } from '@/components/icons';
import { api } from '@/lib/api';
import { STEPS, stepById, stepByPath, type StepId } from '@/lib/journey';
import { getTheme, setTheme } from '@/lib/theme';
import { canEnter, firstBlocking, stepCheck, useDraft } from '@/state/draft';

export function Shell() {
  const { draft, dispatch } = useDraft();
  const nav = useNavigate();
  const loc = useLocation();
  const [dark, setDark] = useState(getTheme() === 'dark');
  const [confirm, setConfirm] = useState(false);
  const step = stepByPath(loc.pathname);
  const onJourney = !!step;

  // move focus to the page heading on step change (keyboard and screen-reader users)
  useEffect(() => { document.getElementById('step-heading')?.focus(); }, [loc.pathname]);

  const status = Object.fromEntries(STEPS.map((s) => {
    const enter = canEnter(s.id, draft);
    const st: StepStatus = s.id === step?.id ? 'current' : !enter.ok ? 'blocked' : stepCheck(s.id, draft).ok ? 'complete' : 'available';
    return [s.id, st];
  })) as Record<StepId, StepStatus>;
  const reasons = Object.fromEntries(STEPS.map((s) => [s.id, canEnter(s.id, draft).reasons[0]])) as Partial<Record<StepId, string>>;
  const mode = draft.mode;

  return (
    <div className="flex min-h-screen flex-col">
      <a className="skip-link" href="#main" onClick={(e) => { e.preventDefault(); document.getElementById('main')?.focus(); }}>Skip to main content</a>
      <header className="sticky top-0 z-30 border-b border-line bg-surface/80 backdrop-blur">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center gap-x-3 gap-y-1 px-4 py-2.5">
          <Link to="/start" className="flex items-center gap-2 font-semibold">
            <span aria-hidden className="grid size-8 place-items-center rounded-lg bg-gradient-to-br from-primary to-brand text-sm font-bold text-primary-ink shadow-sm">S</span>
            <span>SynthForge</span>
          </Link>
          <span className="hidden text-xs text-muted sm:inline">Test data with an answer key</span>
          <span className="flex-1" />
          <Link to="/about" className="text-sm underline-offset-2 hover:underline">How it works</Link>
          {mode && <Badge tone="info" className="hidden sm:inline-flex">Mode: {mode.toUpperCase()}</Badge>}
          <Badge tone="ok" className="hidden md:inline-flex"><IconShield size={12} /> Fictional data only</Badge>
          {draft.mode && <Button size="sm" variant="ghost" onClick={() => setConfirm(true)}>Start over</Button>}
          <Button size="sm" variant="ghost" aria-pressed={dark} aria-label={dark ? 'Switch to light theme' : 'Switch to dark theme'} onClick={() => { const n = !dark; setDark(n); setTheme(n ? 'dark' : 'light'); }}>
            {dark ? <IconSun /> : <IconMoon />}
          </Button>
        </div>
      </header>
      <SourceBanner source={api.source} />
      {onJourney && <Stepper current={step!.id} status={status} blockedReason={reasons} onNavigate={(id) => nav(stepById(id).path)} />}
      <main id="main" tabIndex={-1} className="flex-1 outline-none"><Outlet /></main>
      <Dialog open={confirm} onClose={() => setConfirm(false)} title="Start over?" footer={<><Button onClick={() => setConfirm(false)}>Keep my work</Button><Button variant="danger" onClick={() => { dispatch({ type: 'reset' }); setConfirm(false); nav('/start'); }}>Discard and restart</Button></>}>
        This clears your mode, schema, scenario and any run from this browser.
      </Dialog>
    </div>
  );
}

/** Blocks a step until every earlier step is valid, and says exactly what is missing. */
export function StepGuard({ id, children }: { id: StepId; children: React.ReactNode }) {
  const { draft } = useDraft();
  const c = canEnter(id, draft);
  if (c.ok) return <>{children}</>;
  const blocker = firstBlocking(id, draft)!;
  return (
    <div className="mx-auto max-w-2xl px-4 py-10">
      <Card role="alert">
        <h1 className="text-xl font-semibold" tabIndex={-1} id="step-heading">{stepById(id).label} is locked</h1>
        <p className="mt-2 text-muted">{c.reasons[0]}</p>
        <Link className="mt-4 inline-flex min-h-10 items-center rounded-md border border-primary bg-primary px-4 text-sm font-medium text-primary-ink" to={stepById(blocker).path}>Go to {stepById(blocker).label}</Link>
      </Card>
    </div>
  );
}

export const IndexRedirect = () => <Navigate to="/start" replace />;
export function NotFound() {
  return (
    <div className="mx-auto max-w-2xl px-4 py-10">
      <Card><h1 className="text-xl font-semibold" tabIndex={-1} id="step-heading">Page not found</h1><p className="mt-2 text-muted">That address is not part of the journey.</p><Link className="mt-3 inline-block underline" to="/start">Back to Start</Link></Card>
    </div>
  );
}

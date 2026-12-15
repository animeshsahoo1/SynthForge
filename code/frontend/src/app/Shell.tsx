import { useEffect, useState } from 'react';
import { Link, Navigate, Outlet, useLocation, useNavigate } from 'react-router-dom';
import { Badge, Button, Card, Dialog } from '@/components/ui';
import { SourceBanner } from '@/components/feedback';
import { Stepper, type StepStatus } from '@/components/Stepper';
import { IconArrowRight, IconInfo, IconLock, IconMoon, IconShield, IconSun, LogoMark } from '@/components/icons';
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

  const toggleTheme = () => { const n = !dark; setDark(n); setTheme(n ? 'dark' : 'light'); };
  const active = loc.pathname === '/about';

  return (
    <div className="min-h-screen lg:grid lg:grid-cols-[17.5rem_minmax(0,1fr)]">
      <a className="skip-link" href="#main" onClick={(e) => { e.preventDefault(); document.getElementById('main')?.focus(); }}>Skip to main content</a>
      {/* Console rail: one element; a sticky top bar on narrow screens, a full-height column on wide ones. */}
      <aside aria-label="SynthForge" className="sf-rail sf-rail-glow sticky top-0 z-30 flex flex-wrap items-center gap-x-1.5 gap-y-3 border-b border-line px-4 py-3 lg:h-screen lg:flex-col lg:flex-nowrap lg:items-stretch lg:gap-0 lg:border-b-0 lg:border-r lg:px-3 lg:py-5">
        <Link to="/start" className="flex items-center gap-2.5 rounded-lg px-1 py-0.5 lg:px-3">
          <LogoMark size={30} />
          <span className="leading-tight max-[400px]:sr-only">
            <span className="block text-[15px] font-semibold tracking-tight">SynthForge</span>
            <span className="hidden text-[12px] text-muted lg:block">Test data with an answer key</span>
          </span>
        </Link>
        <span className="flex-1 lg:hidden" />
        {onJourney && (
          <div className="order-last w-full lg:order-none lg:mt-8 lg:min-h-0 lg:flex-1 lg:overflow-y-auto lg:[scrollbar-width:thin]">
            <Stepper current={step!.id} status={status} blockedReason={reasons} onNavigate={(id) => nav(stepById(id).path)} />
          </div>
        )}
        {!onJourney && (
          <div className="hidden lg:mt-8 lg:block lg:flex-1 lg:px-1">
            <Link to={draft.mode ? '/schema' : '/start'} className="group flex items-center justify-between gap-2 rounded-xl bg-surface-2 px-3 py-3 text-[13px] font-medium shadow-[inset_0_0_0_1px_var(--line)] transition-colors duration-150 hover:bg-surface-3">
              <span><span className="sf-eyebrow block">Journey</span><span className="mt-1 block">Back to the journey</span></span>
              <IconArrowRight size={15} className="text-muted transition-transform duration-200 ease-[var(--ease-out)] group-hover:translate-x-0.5 group-hover:text-ink" />
            </Link>
          </div>
        )}
        <div className="flex items-center gap-1 lg:mt-3 lg:flex-col lg:items-stretch lg:gap-3 lg:border-t lg:border-line lg:pt-4">
          <div className="hidden flex-wrap gap-1.5 px-3 lg:flex">
            {mode && <Badge tone="info" className="font-mono text-[11px]">Mode: {mode.toUpperCase()}</Badge>}
            <Badge tone="ok"><IconShield size={12} /> Fictional data only</Badge>
          </div>
          <div className="flex items-center gap-1 lg:px-1">
            <Link to="/about" aria-current={active ? 'page' : undefined}
              className={`inline-flex min-h-8 shrink-0 items-center gap-1.5 whitespace-nowrap rounded-full px-3 text-[13px] font-medium transition-colors duration-150 hover:bg-surface-3 hover:text-ink ${active ? 'bg-surface-3 text-ink' : 'text-muted'}`}><IconInfo size={14} className="hidden lg:block" />How it works</Link>
            <span className="hidden flex-1 lg:block" />
            {draft.mode && <Button size="sm" variant="ghost" className="shrink-0 text-muted hover:text-ink" onClick={() => setConfirm(true)}>Start over</Button>}
            <Button size="sm" variant="ghost" className="w-8 shrink-0 !px-0 text-muted hover:text-ink" aria-pressed={dark} aria-label={dark ? 'Switch to light theme' : 'Switch to dark theme'} onClick={toggleTheme}>
              {dark ? <IconSun /> : <IconMoon />}
            </Button>
          </div>
        </div>
      </aside>
      <div className="flex min-h-screen min-w-0 flex-col">
        <SourceBanner source={api.source} />
        <main id="main" tabIndex={-1} className="flex flex-1 flex-col outline-none"><div key={loc.pathname} className="sf-step-in flex flex-1 flex-col [&>*]:w-full"><Outlet /></div></main>
        <footer className="border-t border-line">
          <div className="mx-auto flex max-w-6xl flex-wrap items-center gap-x-4 gap-y-1 px-5 py-4 text-xs text-faint sm:px-8 lg:px-12">
            <span className="flex items-center gap-1.5"><LogoMark size={16} /> SynthForge</span>
            <span>Fictional records only. Same configuration and seed, same files.</span>
          </div>
        </footer>
      </div>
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
    <div className="mx-auto max-w-xl px-4 py-16">
      <Card role="alert" className="p-7">
        <span aria-hidden className="grid size-10 place-items-center rounded-xl bg-surface-2 text-muted"><IconLock size={18} /></span>
        <h1 className="mt-5 text-[40px] leading-none" tabIndex={-1} id="step-heading">{stepById(id).label} is locked</h1>
        <p className="mt-1.5 text-muted">{c.reasons[0]}</p>
        <Link className="sf-btn mt-6 inline-flex min-h-10 items-center gap-1.5 rounded-full bg-primary px-5 text-sm font-medium text-primary-ink shadow-sf-sm hover:bg-primary/88" to={stepById(blocker).path}>Go to {stepById(blocker).label} <IconArrowRight /></Link>
      </Card>
    </div>
  );
}

export const IndexRedirect = () => <Navigate to="/start" replace />;
export function NotFound() {
  return (
    <div className="mx-auto max-w-xl px-4 py-16">
      <Card className="p-7"><p className="sf-display sf-outline-num text-[88px] leading-none">404</p><h1 className="mt-2 text-[40px] leading-none" tabIndex={-1} id="step-heading">Page not found</h1><p className="mt-1.5 text-muted">That address is not part of the journey.</p><Link className="mt-5 inline-flex items-center gap-1 font-medium text-brand underline-offset-4 hover:underline" to="/start">Back to Start <IconArrowRight size={14} /></Link></Card>
    </div>
  );
}

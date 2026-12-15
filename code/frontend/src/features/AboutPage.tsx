import { useEffect, useRef, useState } from 'react';
import { ClassGlyph, IconCheck, IconShield } from '@/components/icons';
import { CLASSES, type RecordClass } from '@/lib/classes';

interface Stage { id: string; title: string; owner: string; does: string; privacy?: string }
const STAGES: Stage[] = [
  { id: 'ui', title: 'This UI', owner: 'Module 5', does: 'Guides the eight-step journey, enforces step gating, shows previews, highlights planted defects and reports results. It talks to the backend only through one API layer.' },
  { id: 'schema', title: 'Schema service', owner: 'Backend', does: 'Imports canonical JSON or SQL DDL (definitions only), validates the schema and relationships.', privacy: 'Privacy gate: rejects INSERT/COPY/VALUES, credentials, confidential labels and data-shaped uploads, and explains why.' },
  { id: 'rules', title: 'Rules and scenario', owner: 'Backend', does: 'Resolves the quality mix (rule, entity, dataset, profile) with round-half-up budgets and pre-flight checks.' },
  { id: 'gen', title: 'Generator', owner: 'Backend', does: 'Creates valid, relationally consistent records from the schema, reproducibly from the seed.' },
  { id: 'inject', title: 'Defect injector', owner: 'Backend', does: 'Plants bad, anomaly and boundary cases (one per row) and writes every one to the anomaly ledger, the answer key.' },
  { id: 'write', title: 'Writers', owner: 'Backend', does: 'Writes CSV, JSON, JSONL and SQL INSERT, with a manifest of files, counts and SHA-256 checksums.' },
  { id: 'validate', title: 'Validator', owner: 'Backend', does: 'Runs the checks and reconciles them against the ledger: found everything planted, flagged nothing unplanted.' },
];
function useRevealOnce<T extends HTMLElement>() {
  const ref = useRef<T>(null);
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    if (!('IntersectionObserver' in window)) { el.dataset.visible = ''; return; }
    const io = new IntersectionObserver((es) => { if (es.some((e) => e.isIntersecting)) { el.dataset.visible = ''; io.disconnect(); } }, { threshold: 0.2 });
    io.observe(el);
    return () => io.disconnect();
  }, []);
  return ref;
}

const KINDS: { cls: RecordClass; title: string; text: string }[] = [
  { cls: 'bad', title: 'Bad', text: 'Must fail validation. Used to prove the checks catch it.' },
  { cls: 'anomaly', title: 'Anomaly', text: 'Valid but unusual. Should be flagged, not rejected.' },
  { cls: 'boundary_valid', title: 'Boundary', text: 'Valid, exactly at a limit. Must pass.' },
];

export function AboutPage() {
  const [sel, setSel] = useState('ui');
  const cur = STAGES.find((s) => s.id === sel)!;
  const idx = STAGES.findIndex((s) => s.id === sel);
  const rail = useRevealOnce<HTMLOListElement>();
  return (
    <div className="mx-auto max-w-6xl px-5 pb-10 pt-5 sm:px-8 sm:pt-7 lg:px-10">
      <header className="grid gap-5 border-b border-line pb-6 xl:grid-cols-[minmax(0,1fr)_minmax(0,22rem)] xl:items-end">
        <div>
          <h1 id="step-heading" tabIndex={-1} className="max-w-3xl text-[40px] leading-[0.95] sm:text-[48px]">How SynthForge works</h1>
          <p className="mt-2 max-w-2xl text-[15px] leading-relaxed text-muted">Test data with an answer key. Plant known problems, then prove which ones your checks catch.</p>
        </div>
        <dl className="grid grid-cols-3 gap-px overflow-hidden rounded-2xl bg-line text-center shadow-sf-sm">
          {[['Fictional', 'records only'], ['1 seed', 'same files'], ['1 ledger', 'every defect']].map(([a, b]) => (
            <div key={a} className="bg-surface px-3 py-4"><dt className="sf-display text-[24px] leading-none">{a}</dt><dd className="mt-0.5 text-xs text-muted">{b}</dd></div>
          ))}
        </dl>
      </header>

      <section aria-labelledby="pipeline-h" className="mt-8">
        <div className="flex flex-wrap items-baseline justify-between gap-2">
          <h2 id="pipeline-h" className="sf-display text-[24px] leading-none">From schema to proof</h2>
          <p className="text-[13px] text-muted">Select a stage to see what it does.</p>
        </div>
        <ol ref={rail} role="group" aria-label="Pipeline from schema to validation" className="sf-reveal mt-5 grid grid-cols-2 gap-2 sm:grid-cols-4 xl:grid-cols-7">
          {STAGES.map((s, i) => {
            const on = sel === s.id;
            return (
              <li key={s.id} className="relative">
                <button type="button" aria-pressed={on} aria-label={`${s.title}: ${s.does}`} onClick={() => setSel(s.id)}
                  className={`sf-btn flex h-full w-full flex-col rounded-xl p-3.5 text-left ${on ? 'sf-edge shadow-sf-md' : 'sf-card sf-hover'}`}>
                  <span className="flex items-center justify-between">
                    <span className={`font-mono text-[11px] font-medium ${on ? 'text-brand' : 'text-faint'}`}>{String(i + 1).padStart(2, '0')}</span>
                    <span aria-hidden className={`size-1.5 rounded-full transition-colors duration-150 ${on ? 'bg-brand' : i < idx ? 'bg-primary' : 'bg-line-strong'}`} />
                  </span>
                  <span className="mt-5 text-sm font-semibold leading-snug">{s.title}</span>
                  <span className="mt-0.5 text-xs text-muted">{s.owner}</span>
                </button>
              </li>
            );
          })}
        </ol>
        <div aria-live="polite" className="mt-3 grid gap-4 rounded-xl bg-surface-2/70 p-5 sm:grid-cols-[12rem_minmax(0,1fr)]">
          <h2 className="text-[15px] font-semibold tracking-tight">{cur.title} <span className="block text-xs font-normal text-muted">({cur.owner})</span></h2>
          <div>
            <p className="text-sm leading-relaxed">{cur.does}</p>
            {cur.privacy && <p className="mt-2 flex items-start gap-2 text-sm text-ok"><IconShield size={15} className="mt-0.5 flex-none" />{cur.privacy}</p>}
          </div>
        </div>
      </section>

      <section aria-labelledby="kinds-h" className="mt-8">
        <h2 id="kinds-h" className="sf-display text-[24px] leading-none">The three kinds of record</h2>
        <p className="mt-3 max-w-2xl text-[15px] text-muted">Everything else in a pack is valid. These are the rows the answer key lists, each with the check that must react.</p>
        <ul className="mt-5 grid gap-px overflow-hidden rounded-xl bg-line shadow-sf-sm sm:grid-cols-3">
          {KINDS.map((k) => (
            <li key={k.cls} className="bg-surface p-5">
              <span className="grid size-9 place-items-center rounded-lg" style={{ background: CLASSES[k.cls].bgVar }}><ClassGlyph cls={k.cls} size={14} /></span>
              <strong className="mt-4 block text-[15px] font-semibold" style={{ color: CLASSES[k.cls].colorVar }}>{k.title}</strong>
              <span className="mt-1 block text-sm text-muted">{k.text}</span>
            </li>
          ))}
        </ul>
      </section>

      <section aria-labelledby="limits-h" className="mt-8 grid gap-4 border-t border-line pt-6 lg:grid-cols-[16rem_minmax(0,1fr)]">
        <h2 id="limits-h" className="sf-display text-[24px] leading-none">Privacy and limits</h2>
        <ul className="space-y-3 text-sm text-muted">
          {['Only schema definitions are accepted. No dataset can be uploaded.', 'All generated records are fictional.', "Until the backend is connected, this UI runs on organizer sample data and labels it as a fixture. Progress is simulated and reports are the organizer's, not live validation."].map((t) => (
            <li key={t} className="flex gap-3"><IconCheck size={15} className="mt-0.5 flex-none text-ok" /><span>{t}</span></li>
          ))}
        </ul>
      </section>
    </div>
  );
}

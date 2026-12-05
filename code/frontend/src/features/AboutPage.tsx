import { useState } from 'react';
import { Card } from '@/components/ui';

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
const W = 150, H = 46, GAP = 22;

export function AboutPage() {
  const [sel, setSel] = useState('ui');
  const cur = STAGES.find((s) => s.id === sel)!;
  const width = STAGES.length * (W + GAP);
  return (
    <div className="mx-auto max-w-5xl space-y-4">
      <div>
        <h1 id="step-heading" tabIndex={-1} className="text-2xl font-semibold">How SynthForge works</h1>
        <p className="mt-1 text-muted">Test data with an answer key. Plant known problems, then prove which ones your checks catch.</p>
      </div>
      <Card className="space-y-3">
        <div className="overflow-x-auto">
          <svg role="group" aria-label="Pipeline from schema to validation" width={width} height={H + 24} viewBox={`0 0 ${width} ${H + 24}`} className="max-w-none">
            {STAGES.map((s, i) => {
              const x = 6 + i * (W + GAP);
              return (
                <g key={s.id}>
                  {i > 0 && <path d={`M${x - GAP} ${12 + H / 2} H${x - 4}`} stroke="var(--ink-muted)" strokeWidth="1.5" markerEnd="url(#a)" />}
                  <g role="button" tabIndex={0} aria-pressed={sel === s.id} aria-label={`${s.title}: ${s.does}`} className="cursor-pointer" onClick={() => setSel(s.id)} onKeyDown={(e) => (e.key === 'Enter' || e.key === ' ') && (e.preventDefault(), setSel(s.id))}>
                    <rect x={x} y="12" width={W} height={H} rx="6" fill={sel === s.id ? 'var(--surface-2)' : 'var(--surface)'} stroke={sel === s.id ? 'var(--brand)' : 'var(--line)'} strokeWidth="2" />
                    <text x={x + W / 2} y={12 + 20} textAnchor="middle" fontSize="13" fontWeight="600" fill="var(--ink)">{s.title}</text>
                    <text x={x + W / 2} y={12 + 36} textAnchor="middle" fontSize="10" fill="var(--ink-muted)">{s.owner}</text>
                  </g>
                </g>
              );
            })}
            <defs><marker id="a" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto"><path d="M0 0 10 5 0 10z" fill="var(--ink-muted)" /></marker></defs>
          </svg>
        </div>
        <div aria-live="polite" className="rounded-md bg-surface-2 p-3">
          <h2 className="font-semibold">{cur.title} <span className="text-xs font-normal text-muted">({cur.owner})</span></h2>
          <p className="text-sm">{cur.does}</p>
          {cur.privacy && <p className="mt-1 text-sm text-ok">{cur.privacy}</p>}
        </div>
      </Card>
      <Card>
        <h2 className="mb-2 font-semibold">The three kinds of record</h2>
        <ul className="grid gap-2 text-sm sm:grid-cols-3">
          <li><strong>▲ Bad</strong><br />Must fail validation. Used to prove the checks catch it.</li>
          <li><strong>◆ Anomaly</strong><br />Valid but unusual. Should be flagged, not rejected.</li>
          <li><strong>■ Boundary</strong><br />Valid, exactly at a limit. Must pass.</li>
        </ul>
      </Card>
      <Card>
        <h2 className="mb-2 font-semibold">Privacy and limits</h2>
        <ul className="list-disc space-y-1 pl-5 text-sm text-muted">
          <li>Only schema definitions are accepted. No dataset can be uploaded.</li>
          <li>All generated records are fictional.</li>
          <li>Until the backend is connected, this UI runs on organizer sample data and labels it as a fixture. Progress is simulated and reports are the organizer's, not live validation.</li>
        </ul>
      </Card>
    </div>
  );
}

import { createContext, useContext, useEffect, useMemo, useReducer, type Dispatch, type ReactNode } from 'react';
import type { CanonicalSchema } from '@/lib/types';
import type { ModeId, RunHandle, SavedConfig, Scenario } from '@/lib/api';
import { STEPS, type StepId } from '@/lib/journey';
import { validateScenario, validateSchema } from '@/lib/validation';

/** Everything the user has configured. Persisted so back-navigation and refresh keep it. */
export interface Draft {
  mode: ModeId | null;
  schema: CanonicalSchema | null;
  schemaSource: { kind: 'sample' | 'upload' | 'designed'; name: string } | null;
  scenario: Scenario | null;
  cleanConfirmed: boolean;
  defectsConfirmed: boolean;
  run: RunHandle | null;
  runDone: boolean;
  /** the saved configuration this draft was opened from or last saved as (null: never saved) */
  config?: { id: string; name: string; version: number } | null;
  /** step 9: where this run's tables were last loaded (schema or file); only counts for the same run */
  loaded?: { runId: string; where: string } | null;
}

export const EMPTY_DRAFT: Draft = { mode: null, schema: null, schemaSource: null, scenario: null, cleanConfirmed: false, defectsConfirmed: false, run: null, runDone: false, config: null };
const KEY = 'synthforge.draft.v1';

export type DraftAction =
  | { type: 'setMode'; mode: ModeId }
  | { type: 'setSchema'; schema: CanonicalSchema; source: NonNullable<Draft['schemaSource']> }
  | { type: 'patchSchema'; schema: CanonicalSchema }
  | { type: 'clearSchema' }
  | { type: 'setScenario'; scenario: Scenario }
  | { type: 'confirmClean'; value: boolean }
  | { type: 'confirmDefects'; value: boolean }
  | { type: 'setRun'; run: RunHandle | null }
  | { type: 'runDone'; value: boolean }
  | { type: 'loadConfig'; config: SavedConfig }
  | { type: 'setConfigRef'; config: Draft['config'] }
  | { type: 'setLoaded'; loaded: Draft['loaded'] }
  | { type: 'reset' };

export function draftReducer(d: Draft, a: DraftAction): Draft {
  switch (a.type) {
    case 'setMode':
      if (d.mode === a.mode) return d;
      return { ...EMPTY_DRAFT, mode: a.mode }; // a different mode is a different project
    case 'setSchema':
      return { ...d, schema: a.schema, schemaSource: a.source, cleanConfirmed: false, defectsConfirmed: false, run: null, runDone: false };
    case 'clearSchema': // back to the import step of the same mode: the scenario and the run belonged to that schema
      return { ...EMPTY_DRAFT, mode: d.mode };
    case 'patchSchema': // designer edits keep the source label but invalidate downstream confirmations
      return { ...d, schema: a.schema, schemaSource: d.schemaSource ? { ...d.schemaSource, kind: d.schemaSource.kind === 'sample' ? 'designed' : d.schemaSource.kind } : { kind: 'designed', name: a.schema.schema_id }, cleanConfirmed: false, defectsConfirmed: false, run: null, runDone: false };
    case 'setScenario':
      return { ...d, scenario: a.scenario, defectsConfirmed: false, run: null, runDone: false };
    case 'confirmClean': return { ...d, cleanConfirmed: a.value };
    case 'confirmDefects': return { ...d, defectsConfirmed: a.value };
    case 'setRun': return { ...d, run: a.run, runDone: false };
    case 'runDone': return { ...d, runDone: a.value };
    case 'loadConfig': // a saved configuration brings its own schema and scenario: start at the Scenario step
      return { ...EMPTY_DRAFT, mode: a.config.mode, schema: a.config.schema, schemaSource: { kind: 'upload', name: a.config.name }, scenario: a.config.scenario, cleanConfirmed: true, config: { id: a.config.id, name: a.config.name, version: a.config.version } };
    case 'setConfigRef': return { ...d, config: a.config };
    case 'setLoaded': return { ...d, loaded: a.loaded };
    case 'reset': return EMPTY_DRAFT;
  }
}

export interface StepCheck { ok: boolean; reasons: string[] }

/** Per-step validity: the single source of truth for "can the user move on". */
export function stepCheck(id: StepId, d: Draft): StepCheck {
  const r: string[] = [];
  switch (id) {
    case 'start': if (!d.mode) r.push('Select a generation mode.'); break;
    case 'schema': for (const i of validateSchema(d.schema).slice(0, 3)) r.push(i.message); break;
    case 'clean-preview': if (!d.cleanConfirmed) r.push('Review the valid sample and confirm it looks right.'); break;
    case 'scenario': for (const i of validateScenario(d.scenario, d.schema).slice(0, 3)) r.push(i.message); break;
    case 'defect-preview': if (!d.defectsConfirmed) r.push('Review the injected defects and confirm.'); break;
    case 'generate': if (!d.run) r.push('Start the generation.'); else if (!d.runDone) r.push('Generation has not finished.'); break;
    case 'results': if (!d.runDone) r.push('No completed run yet.'); break;
    case 'validate': if (!d.runDone) r.push('No completed run yet.'); break;
    case 'load': if (!d.loaded || d.loaded.runId !== d.run?.runId) r.push('Nothing loaded yet (optional).'); break;
  }
  return { ok: r.length === 0, reasons: r };
}

/** A step can be entered once every earlier step is valid. */
export function canEnter(id: StepId, d: Draft): StepCheck {
  const idx = STEPS.findIndex((s) => s.id === id);
  for (let i = 0; i < idx; i++) {
    const c = stepCheck(STEPS[i]!.id, d);
    if (!c.ok) return { ok: false, reasons: [`${STEPS[i]!.label}: ${c.reasons[0]}`] };
  }
  return { ok: true, reasons: [] };
}

export function firstBlocking(id: StepId, d: Draft): StepId | null {
  const idx = STEPS.findIndex((s) => s.id === id);
  for (let i = 0; i < idx; i++) if (!stepCheck(STEPS[i]!.id, d).ok) return STEPS[i]!.id;
  return null;
}

function load(): Draft {
  try {
    const raw = sessionStorage.getItem(KEY);
    if (!raw) return EMPTY_DRAFT;
    const parsed = JSON.parse(raw) as { v: number; draft: Draft };
    return parsed.v === 1 ? { ...EMPTY_DRAFT, ...parsed.draft } : EMPTY_DRAFT;
  } catch { return EMPTY_DRAFT; }
}

const Ctx = createContext<{ draft: Draft; dispatch: Dispatch<DraftAction> } | null>(null);
export function DraftProvider({ children, initial }: { children: ReactNode; initial?: Draft }) {
  const [draft, dispatch] = useReducer(draftReducer, initial ?? EMPTY_DRAFT, (i) => (initial ? i : load()));
  useEffect(() => {
    try { sessionStorage.setItem(KEY, JSON.stringify({ v: 1, draft })); } catch { /* storage full or unavailable */ }
  }, [draft]);
  const value = useMemo(() => ({ draft, dispatch }), [draft]);
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}
export function useDraft() {
  const c = useContext(Ctx);
  if (!c) throw new Error('useDraft must be used inside <DraftProvider>');
  return c;
}

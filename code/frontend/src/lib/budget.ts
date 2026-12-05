import type { Catalog } from './types';
import type { Scenario } from './api/contract';

/** FAQ Q19: round_half_up(rows x percent / 100). */
export const roundHalfUp = (x: number): number => Math.floor(x + 0.5 + 1e-9);

export type MixClass = 'bad' | 'anomaly' | 'boundary_valid';
export const MIX_KEY: Record<MixClass, 'badPct' | 'anomalyPct' | 'boundaryPct'> = { bad: 'badPct', anomaly: 'anomalyPct', boundary_valid: 'boundaryPct' };

export type Level = 'rule' | 'entity' | 'dataset';

/** Percentage that applies to an entity for a class: entity override wins over dataset. */
export function pctFor(s: Scenario, entity: string, cls: MixClass): { pct: number; level: Level } {
  const o = s.entityMix?.[entity]?.[MIX_KEY[cls]];
  return o !== undefined && !Number.isNaN(o) ? { pct: o, level: 'entity' } : { pct: s[MIX_KEY[cls]], level: 'dataset' };
}

export interface BudgetLine {
  cls: MixClass;
  entity: string;
  rows: number;
  pct: number;
  level: Level;
  exact: number;
  budget: number;
  /** rows reserved by rules with explicit counts or percentages */
  explicit: number;
  /** rows left for weighted rules */
  remaining: number;
  /** final planned rows (a rule that asks for more than the percentage wins) */
  planned: number;
  roundsToZero: boolean;
  formula: string;
}

export function classOfDefect(catalog: Catalog | undefined, defectId: string): MixClass {
  const c = catalog?.defects.find((d) => d.defect_id === defectId)?.class;
  return c === 'anomaly' ? 'anomaly' : c === 'boundary_valid' ? 'boundary_valid' : 'bad';
}

export function resolveBudget(s: Scenario, catalog: Catalog | undefined): BudgetLine[] {
  const out: BudgetLine[] = [];
  for (const [entity, rows] of Object.entries(s.volume)) {
    if (!Number.isFinite(rows)) continue;
    for (const cls of ['bad', 'anomaly', 'boundary_valid'] as const) {
      const { pct: rawPct, level } = pctFor(s, entity, cls);
      const pct = Number.isFinite(rawPct) ? rawPct : 0;
      const rules = s.defects.filter((d) => d.entity === entity && classOfDefect(catalog, d.defectId) === cls);
      const explicit = rules.reduce((n, r) => n + (r.count ?? (r.pct !== undefined ? roundHalfUp((rows * r.pct) / 100) : 0)), 0);
      const exact = (rows * pct) / 100;
      const budget = roundHalfUp(exact);
      const planned = Math.max(budget, explicit);
      if (pct === 0 && explicit === 0) continue;
      out.push({
        cls, entity, rows, pct, level, exact, budget, explicit, remaining: Math.max(0, budget - explicit), planned,
        roundsToZero: pct > 0 && budget === 0 && explicit === 0,
        formula: `${pct}% × ${rows} = ${Number(exact.toFixed(2))} → ${budget}`,
      });
    }
  }
  return out;
}

export interface Warning { id: string; severity: 'error' | 'warn'; text: string }

/** Pre-flight checks shown before Generate (FAQ Q18-Q20). */
export function preflight(s: Scenario, catalog: Catalog | undefined, schemaEntities: { name: string; fields: { name: string }[] }[]): Warning[] {
  const w: Warning[] = [];
  const lines = resolveBudget(s, catalog);
  for (const l of lines) {
    if (l.roundsToZero) w.push({ id: `zero-${l.entity}-${l.cls}`, severity: 'warn', text: `${l.entity}: ${l.pct}% ${label(l.cls)} of ${l.rows} rows rounds to 0 (${l.formula}), so no ${label(l.cls)} rows will be planted.` });
    if (l.explicit > l.budget && l.explicit > 0 && l.pct > 0) w.push({ id: `over-${l.entity}-${l.cls}`, severity: 'warn', text: `${l.entity}: rules ask for ${l.explicit} ${label(l.cls)} rows but the ${l.pct}% budget is ${l.budget}. Explicit rule counts win.` });
    if (l.planned > l.rows) w.push({ id: `exceeds-${l.entity}-${l.cls}`, severity: 'error', text: `${l.entity}: ${l.planned} ${label(l.cls)} rows planned but only ${l.rows} rows exist.` });
  }
  for (const e of Object.keys(s.volume)) for (const cls of ['bad', 'anomaly', 'boundary_valid'] as const) {
    const rules = s.defects.filter((d) => d.entity === e && classOfDefect(catalog, d.defectId) === cls);
    const l = lines.find((x) => x.entity === e && x.cls === cls);
    if (rules.length && !l) w.push({ id: `idle-${e}-${cls}`, severity: 'warn', text: `${e}: ${rules.length} ${label(cls)} rule${rules.length > 1 ? 's are' : ' is'} selected but the ${label(cls)} percentage is 0 and no count is set, so nothing will be planted. Raise the percentage or set a count.` });
  }
  for (const l of lines) {
    // The budget is shared out by rules that have no count of their own; with none, only the explicit rules plant rows.
    const sharers = s.defects.filter((d) => d.entity === l.entity && classOfDefect(catalog, d.defectId) === l.cls && d.count === undefined && d.pct === undefined);
    if (l.remaining > 0 && sharers.length === 0) w.push({ id: `unfilled-${l.entity}-${l.cls}`, severity: 'warn', text: `${l.entity}: ${l.remaining} of the ${l.budget} ${label(l.cls)} rows in the budget have no rule to plant them${l.explicit > 0 ? ` (rules with counts cover ${l.explicit})` : ''}. Add ${l.cls === 'anomaly' ? 'an' : 'a'} ${label(l.cls)} rule for ${l.entity} without a count to fill the rest.` });
  }
  const totalByEntity = new Map<string, number>();
  for (const l of lines) totalByEntity.set(l.entity, (totalByEntity.get(l.entity) ?? 0) + l.planned);
  for (const [e, n] of totalByEntity) if (n > (s.volume[e] ?? 0)) w.push({ id: `rows-${e}`, severity: 'error', text: `${e}: ${n} deliberate rows exceed ${s.volume[e]} rows (one defect per row).` });
  for (const cls of ['bad', 'anomaly', 'boundary_valid'] as const) {
    const wanted = s[MIX_KEY[cls]] > 0 || Object.values(s.entityMix ?? {}).some((m) => (m[MIX_KEY[cls]] ?? 0) > 0);
    if (wanted && !s.defects.some((d) => classOfDefect(catalog, d.defectId) === cls)) w.push({ id: `norules-${cls}`, severity: 'warn', text: `A ${label(cls)} percentage is set but no ${label(cls)} defect rule is selected, so nothing will be planted.` });
  }
  for (const d of s.defects) {
    const e = schemaEntities.find((x) => x.name === d.entity);
    if (!e) w.push({ id: `rule-entity-${d.id}`, severity: 'error', text: `Rule ${d.id} targets "${d.entity}", which is not in the schema.` });
    else if (d.field && !e.fields.some((f) => f.name === d.field || d.field!.startsWith(`${f.name}.`))) w.push({ id: `rule-field-${d.id}`, severity: 'error', text: `Rule ${d.id} targets ${d.entity}.${d.field}, which is not in the schema.` });
  }
  const dirty = s.badPct > 0 || Object.values(s.entityMix ?? {}).some((m) => (m.badPct ?? 0) > 0);
  if (dirty && s.formats.includes('sql_insert')) w.push({ id: 'fmt-sql_insert', severity: 'warn', text: 'SQL INSERT holds typed values only, so bad rows cannot be written there (FAQ Q26). Bad data goes to the text formats.' });
  return w;
}

const label = (c: MixClass) => (c === 'boundary_valid' ? 'boundary' : c);

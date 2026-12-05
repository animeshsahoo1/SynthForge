import type { BudgetLine, Warning } from './budget';
import { explainNoFit, type ModeKey } from './defectCompat';
import type { CanonicalSchema, Catalog } from './types';

/**
 * Rows the percentages ask for that no defect of that class can legitimately take on that entity
 * (so the engine will report a shortfall instead of injecting them). Derived from the catalog and the
 * schema, using the backend's eligibility rules; nothing is dropped silently.
 */
export function capacityWarnings(budget: BudgetLine[], catalog: Catalog | undefined, mode: ModeKey | undefined, schema: CanonicalSchema): Warning[] {
  const out: Warning[] = [];
  for (const l of budget) {
    if (l.planned <= 0) continue;
    const why = explainNoFit(catalog, mode, schema, l.entity, l.cls);
    if (why) out.push({ id: `capacity-${l.entity}-${l.cls}`, severity: 'warn', text: `${l.entity}: ${l.planned} ${l.cls === 'boundary_valid' ? 'boundary' : l.cls} row${l.planned === 1 ? '' : 's'} requested, but no ${l.cls === 'boundary_valid' ? 'boundary' : l.cls} defect can be planted on ${l.entity}, so expect a shortfall of ${l.planned}. ${why}` });
  }
  return out;
}

/** Requested rows per entity, summed over classes, from the resolved budget. */
export function requestedByEntity(budget: BudgetLine[]): Record<string, number> {
  const r: Record<string, number> = {};
  for (const l of budget) r[l.entity] = (r[l.entity] ?? 0) + l.planned;
  return r;
}

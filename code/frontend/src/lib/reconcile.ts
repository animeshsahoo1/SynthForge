import type { QualityReport } from './types';

/** TP / (TP + FP); null when the denominator is zero (nothing to measure), never a fake 100%. */
export const precision = (tp: number, fp: number): number | null => (tp + fp === 0 ? null : tp / (tp + fp));
export const recall = (tp: number, fn: number): number | null => (tp + fn === 0 ? null : tp / (tp + fn));
export const f1 = (p: number | null, r: number | null): number | null => (p === null || r === null || p + r === 0 ? null : (2 * p * r) / (p + r));

export interface Reconciliation { tp: number; fp: number; fn: number; precision: number | null; recall: number | null; f1: number | null }

/**
 * Reconciliation from a validator report: injected defects (ledger) against what the validator found.
 * TP = injected rows the validator found, FN = injected rows it missed, FP = findings no ledger entry explains.
 * Counts come from the report as given; this does not re-run any validation.
 */
export function reconcile(r: Pick<QualityReport, 'defects_by_type' | 'unexplained_findings' | 'summary'>): Reconciliation {
  let tp = 0, fn = 0;
  for (const d of r.defects_by_type) {
    const found = Math.min(d.injected_rows, d.detected_rows);
    tp += found;
    fn += d.injected_rows - found;
  }
  const fp = Math.max(r.unexplained_findings.length, r.summary.unexplained_findings);
  fn = Math.max(fn, r.summary.missed_defects);
  const p = precision(tp, fp), rc = recall(tp, fn);
  return { tp, fp, fn, precision: p, recall: rc, f1: f1(p, rc) };
}
export const pctText = (x: number | null) => (x === null ? 'n/a' : `${(x * 100).toFixed(1)}%`);

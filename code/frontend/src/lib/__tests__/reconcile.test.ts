import { describe, expect, it } from 'vitest';
import { f1, pctText, precision, recall, reconcile } from '../reconcile';

const rep = (rows: [number, number][], missed = 0, unexplained = 0) => ({
  defects_by_type: rows.map(([i, d], k) => ({ defect_id: `D${k}`, requested_rows: i, injected_rows: i, detected_rows: d })),
  unexplained_findings: Array.from({ length: unexplained }),
  summary: { missed_defects: missed, unexplained_findings: unexplained } as never,
});

describe('reconciliation maths', () => {
  it('uses TP/(TP+FP), TP/(TP+FN) and the harmonic mean', () => {
    expect(precision(8, 2)).toBeCloseTo(0.8);
    expect(recall(8, 2)).toBeCloseTo(0.8);
    expect(f1(0.5, 1)).toBeCloseTo(2 / 3);
  });
  it('returns null (not 100%) for zero denominators', () => {
    expect(precision(0, 0)).toBeNull();
    expect(recall(0, 0)).toBeNull();
    expect(f1(null, 1)).toBeNull();
    expect(f1(0, 0)).toBeNull();
    expect(pctText(null)).toBe('n/a');
  });
  it('derives TP, FN and FP from the report', () => {
    const r = reconcile(rep([[4, 4], [3, 2]], 0, 1));
    expect(r).toMatchObject({ tp: 6, fn: 1, fp: 1 });
    expect(r.precision).toBeCloseTo(6 / 7);
    expect(r.recall).toBeCloseTo(6 / 7);
  });
  it('a perfect match is 100% only because TP>0 with no FP/FN', () => {
    const r = reconcile(rep([[4, 4]]));
    expect(r.precision).toBe(1); expect(r.recall).toBe(1); expect(r.f1).toBe(1);
    expect(reconcile(rep([])).precision).toBeNull();
  });
});

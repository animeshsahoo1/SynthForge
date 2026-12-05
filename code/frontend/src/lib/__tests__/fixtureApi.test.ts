import { describe, expect, it } from 'vitest';
import { api } from '../api';
import { applyScenario } from '../api/fixtureApi';
import type { ModeId } from '../api';

const MODES: ModeId[] = ['etl', 'pipeline', 'api', 'form'];

describe('fixture API (organizer sample ZIP)', () => {
  it('is clearly marked as fixture data', () => { expect(api.source).toBe('fixture'); });

  it('loads the defect catalog and nine profiles', async () => {
    expect((await api.getCatalog()).defects.length).toBeGreaterThanOrEqual(20);
    expect((await api.getProfiles()).map((p) => p.profile_id)).toContain('mixed_quality');
    expect((await api.getProfiles())).toHaveLength(9);
  });

  it.each(MODES)('parses the %s sample schema and default scenario', async (m) => {
    const s = await api.getSampleSchema(m);
    expect(s.entities.length).toBeGreaterThan(0);
    const sc = await api.getDefaultScenario(m);
    expect(sc.seed).not.toBe('');
    expect(Object.keys(sc.volume).length).toBeGreaterThan(0);
    expect(sc.defects.length).toBeGreaterThan(0);
  });

  it('ETL default scenario matches pack P02 (seed, mix)', async () => {
    const sc = await api.getDefaultScenario('etl');
    expect(sc.seed).toBe('20261125');
    expect(sc.profileId).toBe('mixed_quality');
    expect(sc.volume.orders).toBe(80);
    expect(sc.badPct).toBeGreaterThan(0);
    expect(sc.badPct).toBe(8);
    expect(sc.entityMix?.order_items?.anomalyPct).toBe(2);
    expect(sc.entityMix?.orders?.badPct).toBe(12);
    expect(sc.defects.find((d) => d.id === 'D09')?.count).toBe(2);
  });

  it('ETL clean preview has six valid tables with no flagged cells', async () => {
    const sch = await api.getSampleSchema('etl');
    const sc = await api.getDefaultScenario('etl');
    const p = await api.getCleanPreview({ mode: 'etl', schema: sch, scenario: sc });
    expect(p.tables.map((t) => t.entity)).toEqual(['suppliers', 'products', 'customers', 'loyalty_accounts', 'orders', 'order_items']);
    expect(p.tables.every((t) => t.rows.every((r) => !Object.keys(r.flags).length && !r.rowFlags.length))).toBe(true);
    expect(p.tables.find((t) => t.entity === 'orders')!.totalRows).toBe(80);
  });

  it('ETL defect preview flags exactly the ledger rows it can place', async () => {
    const sch = await api.getSampleSchema('etl');
    const sc = await api.getDefaultScenario('etl');
    const d = await api.getDefectPreview({ mode: 'etl', schema: sch, scenario: sc });
    const placed = d.tables.reduce((n, t) => n + t.rows.reduce((m, r) => m + Object.keys(r.flags).length + r.rowFlags.length, 0), 0);
    expect(placed + d.findings.length).toBe(38); // 38 ledger entries in P02
    expect(d.counts.anomaly).toBe(4);
    expect(d.counts.bad).toBe(34);
    // a field-level flag carries original -> injected and an explanation
    const flag = d.tables.flatMap((t) => t.rows).flatMap((r) => Object.values(r.flags)).find((f) => f.defectId === 'INVALID_ENUM')!;
    expect(flag.expectedCheck).toBe('enum');
    expect(flag.explanation).toMatch(/ON_HOLD/);
    // the orphan: removed parent has no row, so it is a finding
    expect(d.findings.some((f) => f.defectId === 'ORPHAN_RECORD' && f.entity === 'customers')).toBe(true);
  });

  it('scenario controls shape the defect preview', async () => {
    const sch = await api.getSampleSchema('etl');
    const sc = await api.getDefaultScenario('etl');
    const none = await api.getDefectPreview({ mode: 'etl', schema: sch, scenario: { ...sc, badPct: 0, anomalyPct: 0, boundaryPct: 0, entityMix: {}, defects: sc.defects.map(({ count: _c, pct: _p, ...d }) => d) } });
    expect(none.tables).toHaveLength(0);
    // rules with an explicit count are still planted when the class percentage is 0
    const explicit = await api.getDefectPreview({ mode: 'etl', schema: sch, scenario: { ...sc, badPct: 0, anomalyPct: 0, boundaryPct: 0, entityMix: {} } });
    expect(explicit.counts.bad + explicit.counts.anomaly + explicit.counts.boundary_valid).toBeGreaterThan(0);
    const noRules = await api.getDefectPreview({ mode: 'etl', schema: sch, scenario: { ...sc, defects: [] } });
    expect(noRules.counts).toEqual({ bad: 0, anomaly: 0, boundary_valid: 0 });
    const onlyOne = applyScenario([{ ledger_id: 'L1', config_rule_id: 'D01', case_class: 'bad', defect_id: 'NULL_VALUE', entity: 'x', record_ref: '', record_position: '', field: '', original_value: '', injected_value: '', expected_check: '', notes: '' }], { ...sc, defects: sc.defects.filter((d) => d.id === 'D01') });
    expect(onlyOne).toHaveLength(1);
  });

  it('pipeline defect preview separates batch-level findings from row flags', async () => {
    const sch = await api.getSampleSchema('pipeline');
    const sc = await api.getDefaultScenario('pipeline');
    const d = await api.getDefectPreview({ mode: 'pipeline', schema: sch, scenario: sc });
    expect(d.findings.map((f) => f.defectId)).toContain('MISSING_BATCH');
    expect(d.counts.bad + d.counts.anomaly + d.counts.boundary_valid).toBe(105);
  });

  it('API mode exposes expected status and errors per case', async () => {
    const sch = await api.getSampleSchema('api');
    const sc = await api.getDefaultScenario('api');
    const d = await api.getDefectPreview({ mode: 'api', schema: sch, scenario: sc });
    const row = d.tables[0]!.rows.find((r) => r.key === 'API-005')!;
    expect(row.cells.expected_status).toBe('422');
    expect(row.cells.expected_errors).toBe('service_code:enum');
    expect(row.flags.service_code?.injected).toBe('TIRE_ROTATION');
  });

  it('form mode shows boundary rows as valid-but-flagged', async () => {
    const sch = await api.getSampleSchema('form');
    const sc = await api.getDefaultScenario('form');
    const d = await api.getDefectPreview({ mode: 'form', schema: sch, scenario: sc });
    expect(d.counts.boundary_valid).toBe(9);
    expect(d.counts.bad).toBe(9);
  });

  it.each(MODES)('quality report for %s is PASS with no missed defects (organizer sample)', async (m) => {
    const r = await api.getQualityReport({ runId: `fx-${m}-1`, startedAt: 1 }, m);
    expect(r.summary.status).toBe('PASS');
    expect(r.summary.missed_defects).toBe(0);
  });

  it('simulated run progresses and is labelled simulated', async () => {
    const h = { runId: 'fx-etl-1', startedAt: Date.now() - 3000 };
    const s = await api.getRunStatus(h);
    expect(s.simulated).toBe(true);
    expect(s.state).toBe('running');
    expect(s.progress).toBeGreaterThan(0.3);
    const done = await api.getRunStatus({ runId: 'fx-etl-2', startedAt: Date.now() - 7000 });
    expect(done.state).toBe('succeeded');
    await api.cancelRun({ runId: 'fx-etl-3', startedAt: Date.now() });
    expect((await api.getRunStatus({ runId: 'fx-etl-3', startedAt: Date.now() })).state).toBe('cancelled');
  });

  it('results list downloadable fixture files', async () => {
    const r = await api.getResults({ runId: 'fx-form-1', startedAt: 1 }, 'form', await api.getDefaultScenario('form'));
    expect(r.files.map((f) => f.fileId)).toEqual(expect.arrayContaining(['ledger', 'manifest', 'report', 'config', 'data:registrations']));
    const f = await api.getFile({ runId: 'fx-form-1', startedAt: 1 }, 'form', 'ledger');
    expect(f.content.startsWith('ledger_id,')).toBe(true);
    expect(r.inventory.length).toBeGreaterThan(0);
  });

  it('import: canonical JSON passes, privacy violations and SQL are explained', async () => {
    const schema = await api.getSampleSchema('form');
    const ok = await api.importSchema({ name: 's.json', text: JSON.stringify(schema), format: 'canonical_json' });
    expect(ok.ok).toBe(true);
    const bad = await api.importSchema({ name: 'd.sql', text: 'INSERT INTO t VALUES (1);', format: 'sql_ddl' });
    expect(bad.ok).toBe(false);
    if (!bad.ok) expect(bad.rejection.rule).toBe('definitions-only');
    const sql = await api.importSchema({ name: 'd.sql', text: 'CREATE TABLE t (id int);', format: 'sql_ddl' });
    expect(sql.ok).toBe(false);
    if (!sql.ok) expect(sql.rejection.rule).toBe('fixture-mode');
    for (const [format, label] of [['json_schema', 'JSON Schema'], ['openapi', 'OpenAPI'], ['csv_dictionary', 'CSV data dictionary']] as const) {
      const text = format === 'csv_dictionary' ? 'field_name,data_type\nid,string\n' : format === 'openapi' ? 'openapi: 3.0.3\n' : '{"type":"object"}';
      const r = await api.importSchema({ name: 'x', text, format });
      expect(r.ok).toBe(false);
      if (!r.ok) { expect(r.rejection.rule).toBe('fixture-mode'); expect(r.rejection.message).toContain(label); }
    }
    const auto = await api.importSchema({ name: 's.json', text: JSON.stringify(schema), format: 'auto' });
    expect(auto.ok).toBe(true);
    const wrong = await api.importSchema({ name: 'x.json', text: '{"hello":1}', format: 'canonical_json' });
    expect(wrong.ok).toBe(false);
  });
});

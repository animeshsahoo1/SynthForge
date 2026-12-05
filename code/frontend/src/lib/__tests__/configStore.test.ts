import { beforeEach, describe, expect, it } from 'vitest';
import { api } from '@/lib/api';
import type { CanonicalSchema } from '@/lib/types';
import type { Scenario } from '@/lib/api';
import { configFile } from '@/features/configs/files';

const schema: CanonicalSchema = { schema_id: 's', entities: [{ name: 't', primary_key: ['id'], fields: [{ name: 'id', type: 'string', required: true }] }], relationships: [], rules: [] };
const scenario: Scenario = { profileId: 'valid', seed: '1', volume: { t: 10 }, badPct: 0, anomalyPct: 0, boundaryPct: 0, defects: [], formats: ['csv'], dateFrom: '2026-01-01', dateTo: '2026-12-31' };
beforeEach(() => localStorage.clear());

describe('saved configurations (demo mode store)', () => {
  it('saves, lists and reopens a configuration', async () => {
    const saved = await api.saveConfig({ name: 'My config', mode: 'etl', schema, scenario });
    expect(saved).toMatchObject({ version: 1, unchanged: false });
    const [row] = await api.listConfigs();
    expect(row).toMatchObject({ id: saved.id, name: 'My config', mode: 'etl', version: 1, versions: 1, entities: ['t'] });
    expect((await api.getConfig(saved.id)).scenario.seed).toBe('1');
  });
  it('a change is a new version and the old one stays readable', async () => {
    const a = await api.saveConfig({ name: 'c', mode: 'etl', schema, scenario });
    const b = await api.saveConfig({ id: a.id, name: 'c', mode: 'etl', schema, scenario: { ...scenario, seed: '2' }, note: 'other seed' });
    expect(b.version).toBe(2);
    expect((await api.getConfig(a.id)).scenario.seed).toBe('2');
    expect((await api.getConfig(a.id, 1)).scenario.seed).toBe('1');
    expect((await api.listConfigVersions(a.id)).map((v) => v.version)).toEqual([1, 2]);
  });
  it('the same content again is not a new version', async () => {
    const a = await api.saveConfig({ name: 'c', mode: 'etl', schema, scenario });
    expect(await api.saveConfig({ id: a.id, name: 'c', mode: 'etl', schema, scenario })).toMatchObject({ unchanged: true, version: 1 });
    expect((await api.listConfigVersions(a.id))).toHaveLength(1);
  });
  it('a clone is independent and remembers its origin', async () => {
    const a = await api.saveConfig({ name: 'base', mode: 'api', schema, scenario });
    const b = await api.cloneConfig(a.id);
    expect(b.id).not.toBe(a.id);
    expect(b.name).toBe('base (copy)');
    const copy = await api.getConfig(b.id);
    expect(copy.parent).toEqual({ id: a.id, version: 1, name: 'base' });
    await api.saveConfig({ id: b.id, name: 'base (copy)', mode: 'api', schema, scenario: { ...scenario, seed: '9' } });
    expect((await api.getConfig(a.id)).scenario.seed).toBe('1');
  });
  it('deletes every version', async () => {
    const a = await api.saveConfig({ name: 'x', mode: 'etl', schema, scenario });
    await api.deleteConfig(a.id);
    expect(await api.listConfigs()).toEqual([]);
    await expect(api.getConfig(a.id)).rejects.toThrow(/No saved configuration/);
  });
  it('refuses an empty or long name', async () => {
    await expect(api.saveConfig({ name: '  ', mode: 'etl', schema, scenario })).rejects.toThrow(/name/);
    await expect(api.saveConfig({ name: 'x'.repeat(81), mode: 'etl', schema, scenario })).rejects.toThrow(/80/);
  });
  it('a downloaded file comes back as a new configuration, and other files are refused', async () => {
    const a = await api.saveConfig({ name: 'shared', mode: 'form', schema, scenario });
    const file = JSON.stringify(configFile(await api.getConfig(a.id)));
    const r = await api.importConfig(file);
    expect(r.ok).toBe(true);
    if (r.ok) { expect(r.id).not.toBe(a.id); expect(r.name).toBe('shared'); expect(r.parent?.id).toBe(a.id); }
    await expect(api.importConfig(JSON.stringify({ hello: 1 }))).rejects.toThrow(/not a SynthForge configuration file/);
    const bad = await api.importConfig('{oops');
    expect(bad.ok).toBe(false);
    const secret = await api.importConfig(JSON.stringify({ format: 'synthforge-config', note: 'password = hunter2hunter2' }));
    expect(secret.ok).toBe(false);
  });
  it('a rerun and a comparison need the backend, and say so', async () => {
    await expect(api.rerun({ runId: 'r', startedAt: 0 })).rejects.toThrow(/needs the backend/);
    await expect(api.compareRuns('a', 'b')).rejects.toThrow(/needs the backend/);
  });
});

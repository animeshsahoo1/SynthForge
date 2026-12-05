import { describe, expect, it, vi } from 'vitest';
import { render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { RouterProvider } from 'react-router-dom';
import { createTestRouter } from '@/app/router';
import { ToastProvider } from '@/components/ui';
import { DraftProvider, EMPTY_DRAFT, type Draft } from '@/state/draft';
import { api } from '@/lib/api';

async function scenarioDraft(): Promise<Draft> {
  const schema = await api.getSampleSchema('etl');
  const scenario = await api.getDefaultScenario('etl');
  return { ...EMPTY_DRAFT, mode: 'etl', schema, schemaSource: { kind: 'sample', name: 's' }, cleanConfirmed: true,
    scenario: { ...scenario, volume: Object.fromEntries(schema.entities.map((e) => [e.name, scenario.volume[e.name] ?? 100])) } };
}
function renderAt(path: string, initial: Draft) {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(<QueryClientProvider client={qc}><ToastProvider><DraftProvider initial={initial}><RouterProvider router={createTestRouter(path)} /></DraftProvider></ToastProvider></QueryClientProvider>);
}

describe('saving a configuration from the Scenario step', () => {
  it('needs a name, then saves version 1; a change saves version 2', async () => {
    renderAt('/scenario', await scenarioDraft());
    const save = await screen.findByRole('button', { name: 'Save configuration' });
    expect(save).toBeDisabled();
    await userEvent.type(screen.getByLabelText('Name'), 'Library loans');
    expect(save).toBeEnabled();
    await userEvent.click(save);
    expect(await screen.findByText(/Saved Library loans as version 1/)).toBeInTheDocument();
    const next = await screen.findByRole('button', { name: 'Save as version 2' });
    await userEvent.click(next);                                          // nothing changed: no second version
    expect(await screen.findByText(/Nothing changed since version 1/)).toBeInTheDocument();
    await userEvent.clear(screen.getByLabelText('Seed'));
    await userEvent.type(screen.getByLabelText('Seed'), '4242');
    await userEvent.click(screen.getByRole('button', { name: 'Save as version 2' }));
    expect(await screen.findByText(/Saved Library loans as version 2/)).toBeInTheDocument();
    expect(await screen.findByRole('button', { name: 'Save as version 3' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Save as a new configuration' })).toBeInTheDocument();
  });

  it('cannot save while the scenario has errors', async () => {
    renderAt('/scenario', await scenarioDraft());
    await userEvent.type(await screen.findByLabelText('Name'), 'x');
    await userEvent.clear(screen.getByLabelText('Seed'));
    expect(await screen.findByRole('button', { name: 'Save configuration' })).toBeDisabled();
    expect(screen.getByText(/Fix the problems above before saving/)).toBeInTheDocument();
  });
});

describe('saved configurations on the Start page', () => {
  it('lists a saved configuration, opens it at the Scenario step, clones and deletes it', async () => {
    const draft = await scenarioDraft();
    const saved = await api.saveConfig({ name: 'Reopen me', mode: 'etl', schema: draft.schema!, scenario: { ...draft.scenario!, seed: '777' }, note: 'first' });
    renderAt('/start', EMPTY_DRAFT);
    const row = (await screen.findByText('Reopen me')).closest('li')!;
    expect(row).toHaveTextContent(/v1/);
    await userEvent.click(within(row).getByRole('button', { name: 'Clone Reopen me' }));
    expect(await screen.findByText('Reopen me (copy)')).toBeInTheDocument();
    await userEvent.click(within(row).getByRole('button', { name: 'Open Reopen me' }));
    expect(await screen.findByRole('heading', { name: 'Scenario' })).toBeInTheDocument();
    expect(await screen.findByDisplayValue('777')).toBeInTheDocument();
    expect(screen.getByDisplayValue('Reopen me')).toBeInTheDocument();    // the name is carried to the save bar
    expect(screen.getByRole('button', { name: 'Save as version 2' })).toBeInTheDocument();
    await api.deleteConfig(saved.id);
  });

  it('asks before replacing work in progress, and deleting asks too', async () => {
    const draft = await scenarioDraft();
    await api.saveConfig({ name: 'Keep me', mode: 'etl', schema: draft.schema!, scenario: draft.scenario! });
    renderAt('/start', draft);
    await userEvent.click(await screen.findByRole('button', { name: 'Open Keep me' }));
    const dlg = await screen.findByRole('dialog', { name: 'Open Keep me?' });
    await userEvent.click(within(dlg).getByRole('button', { name: 'Cancel' }));
    await userEvent.click(screen.getByRole('button', { name: 'Delete Keep me' }));
    await userEvent.click(await screen.findByRole('button', { name: 'Delete all versions' }));
    await waitFor(() => expect(screen.queryByText('Keep me')).toBeNull());
  });

  it('says so when nothing is saved, and explains a file that is not a configuration', async () => {
    renderAt('/start', EMPTY_DRAFT);
    expect(await screen.findByText(/Nothing saved yet/)).toBeInTheDocument();
    const input = screen.getByLabelText('Configuration file');
    await userEvent.upload(input, new File(['{oops'], 'bad.json', { type: 'application/json' }), { applyAccept: false });
    expect(await screen.findByText('Could not import this file')).toBeInTheDocument();
  });
});

describe('rerunning from the Validate step', () => {
  const finished: Draft = { ...EMPTY_DRAFT, mode: 'etl', run: { runId: 'run-first', startedAt: 1 }, runDone: true };
  it('is switched off in demo mode, with the reason', async () => {
    const d = await scenarioDraft();
    renderAt('/validate', { ...d, defectsConfirmed: true, run: { runId: 'run-first', startedAt: 1 }, runDone: true });
    expect(await screen.findByText(/a rerun needs the backend/)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Rerun with the same seed' })).toBeDisabled();
  });
  it('compares two runs file by file when the backend answers', async () => {
    const d = await scenarioDraft();
    Object.defineProperty(api, 'source', { value: 'live', configurable: true });
    const rerun = vi.spyOn(api, 'rerun').mockResolvedValue({ runId: 'run-second', startedAt: 2, rerunOf: 'run-first', varied: false });
    vi.spyOn(api, 'getRunStatus').mockResolvedValue({ runId: 'run-second', state: 'succeeded', progress: 1, stages: [], rowsDone: 1, rowsTotal: 1, elapsedMs: 1, simulated: false });
    const compare = vi.spyOn(api, 'compareRuns').mockResolvedValue({ a: 'run-first', b: 'run-second', seedA: '1', seedB: '1', identical: true, same: 2, different: 0,
      files: [{ path: 'output/data/csv/t.csv', a: 'a'.repeat(64), b: 'a'.repeat(64), same: true }, { path: 'output/anomaly_ledger.csv', a: 'b'.repeat(64), b: 'b'.repeat(64), same: true }] });
    try {
      renderAt('/validate', { ...d, defectsConfirmed: true, run: finished.run, runDone: true });
      await userEvent.click(await screen.findByRole('button', { name: 'Rerun with the same seed' }));
      expect(await screen.findByText(/All 2 files have the same SHA-256 as the first run/)).toBeInTheDocument();
      expect(rerun).toHaveBeenCalledWith({ runId: 'run-first', startedAt: 1 }, undefined);
      expect(compare).toHaveBeenCalledWith('run-first', 'run-second');
      await userEvent.type(screen.getByLabelText('Another seed'), '42');
      rerun.mockResolvedValue({ runId: 'run-third', startedAt: 3, rerunOf: 'run-first', varied: true });
      compare.mockResolvedValue({ a: 'run-first', b: 'run-third', seedA: '1', seedB: '42', identical: false, same: 0, different: 2, files: [{ path: 'x', a: 'a', b: 'b', same: false }, { path: 'y', a: 'c', b: 'd', same: false }] });
      await userEvent.click(screen.getByRole('button', { name: 'Rerun with this seed' }));
      expect(await screen.findByText(/2 of 2 files differ, as intended/)).toBeInTheDocument();
      expect(rerun).toHaveBeenLastCalledWith({ runId: 'run-first', startedAt: 1 }, '42');
    } finally {
      Object.defineProperty(api, 'source', { value: 'fixture', configurable: true });
      vi.restoreAllMocks();
    }
  });
});

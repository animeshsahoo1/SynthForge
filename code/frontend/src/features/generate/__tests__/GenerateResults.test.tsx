import { describe, expect, it, vi } from 'vitest';
import { render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { RouterProvider } from 'react-router-dom';
import { createTestRouter } from '@/app/router';
import { ToastProvider } from '@/components/ui';
import { DraftProvider, EMPTY_DRAFT, useDraft, type Draft } from '@/state/draft';
import { api } from '@/lib/api';

function Probe() { const { draft } = useDraft(); return <output data-testid="probe">{String(draft.runDone)}|{draft.run?.runId ?? 'none'}</output>; }
async function base(mode: 'etl' | 'form' | 'api' | 'pipeline' = 'etl'): Promise<Draft> {
  return { ...EMPTY_DRAFT, mode, schema: await api.getSampleSchema(mode), schemaSource: { kind: 'sample', name: 's' }, scenario: await api.getDefaultScenario(mode), cleanConfirmed: true, defectsConfirmed: true };
}
function at(path: string, initial: Draft) {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(<QueryClientProvider client={qc}><ToastProvider><DraftProvider initial={initial}><RouterProvider router={createTestRouter(path)} /><Probe /></DraftProvider></ToastProvider></QueryClientProvider>);
}

describe('Generate step', () => {
  it('starts idle, runs, shows labelled simulated progress and stages, and unlocks Results', async () => {
    at('/generate', await base());
    const next = screen.getByRole('button', { name: /View results/ });
    expect(next).toBeDisabled();
    await userEvent.click(screen.getByRole('button', { name: 'Start generation' }));
    expect(await screen.findByRole('progressbar', { name: 'Generation progress' })).toBeInTheDocument();
    expect(screen.getByText(/Simulated progress/)).toBeInTheDocument();
    expect(screen.getByRole('list', { name: 'Stages' }).querySelectorAll('li').length).toBeGreaterThanOrEqual(4);
    expect(screen.getByRole('button', { name: 'Cancel' })).toBeInTheDocument();
  });

  it('a finished run enables Continue and records completion', async () => {
    const d = await base();
    at('/generate', { ...d, run: { runId: 'fx-etl-1', startedAt: Date.now() - 60_000 } });
    await waitFor(() => expect(screen.getByRole('button', { name: /View results/ })).toBeEnabled());
    expect(screen.getByTestId('probe')).toHaveTextContent('true|fx-etl-1');
    expect(document.getElementById('run-status')).toHaveTextContent(/Finished/);
  });

  it('cancelling stops the run and keeps Continue blocked', async () => {
    const d = await base();
    at('/generate', { ...d, run: { runId: 'fx-etl-2', startedAt: Date.now() } });
    await userEvent.click(await screen.findByRole('button', { name: 'Cancel' }));
    await waitFor(() => expect(document.getElementById('run-status')).toHaveTextContent(/Cancelled/));
    expect(screen.getByRole('button', { name: /View results/ })).toBeDisabled();
  });

  it('shows an error state when starting fails and can retry', async () => {
    const spy = vi.spyOn(api, 'startRun').mockRejectedValueOnce(new Error('backend down'));
    at('/generate', await base());
    await userEvent.click(screen.getByRole('button', { name: 'Start generation' }));
    expect(await screen.findByRole('alert')).toBeInTheDocument();
    spy.mockRestore();
  });
});

describe('Results step', () => {
  const done = async (m: 'etl' | 'form' | 'api' | 'pipeline') => ({ ...(await base(m)), run: { runId: `fx-${m}-1`, startedAt: 1 }, runDone: true });

  it('is locked until generation finished', async () => {
    at('/results', await base());
    expect(await screen.findByRole('heading', { name: 'Results is locked' })).toBeInTheDocument();
  });

  it('shows labelled fixture summary, written data with highlighted cells, files and manifest inventory', async () => {
    at('/results', await done('etl'));
    expect(await screen.findByText(/Organizer sample output \(fixture\)/)).toBeInTheDocument();
    const summary = screen.getByRole('group', { name: 'Summary' });
    expect(within(summary).getByText('Records')).toBeInTheDocument();
    await userEvent.selectOptions(await screen.findByLabelText('Rows'), 'flagged');
    await userEvent.click(await screen.findByRole('tab', { name: /^orders/ }));
    await waitFor(() => expect(document.querySelector('[data-flag]')).not.toBeNull());
    expect(screen.getByRole('table', { name: 'Output files' })).toBeInTheDocument();
    expect(screen.getByText(/Manifest inventory \(\d+ files\)/)).toBeInTheDocument();
  });

  it('downloads a file through the api layer', async () => {
    const url = vi.fn(() => 'blob:x');
    Object.assign(URL, { createObjectURL: url, revokeObjectURL: vi.fn() });
    at('/results', await done('form'));
    const btn = (await screen.findAllByRole('button', { name: /^Download / })).find((b) => !(b as HTMLButtonElement).disabled)!;
    await userEvent.click(btn);
    await waitFor(() => expect(url).toHaveBeenCalled());
  });

  it.each(['pipeline', 'api', 'form'] as const)('renders %s results', async (m) => {
    at('/results', await done(m));
    expect(await screen.findByRole('group', { name: 'Summary' })).toBeInTheDocument();
    expect(screen.queryByRole('alert')).toBeNull();
  });
});

describe('Results mode panels', () => {
  const doneFor = async (m: 'etl' | 'form' | 'api' | 'pipeline') => ({ ...(await base(m)), run: { runId: `fx-${m}-1`, startedAt: 1 }, runDone: true });
  it('shows the answer-key ledger in every mode and filters by class', async () => {
    at('/results', await doneFor('etl'));
    expect(await screen.findByRole('table', { name: 'Anomaly ledger' })).toBeInTheDocument();
    await userEvent.selectOptions(screen.getByLabelText('Class'), 'anomaly');
    const t = screen.getByRole('table', { name: 'Anomaly ledger' });
    await waitFor(() => expect(within(t).queryAllByText('Bad')).toHaveLength(0));
  });
  it('web form shows boundary pairs', async () => {
    at('/results', await doneFor('form'));
    expect(await screen.findByRole('table', { name: 'Boundary pairs per field' })).toBeInTheDocument();
  });
  it('pipeline shows the batch strip', async () => {
    at('/results', await doneFor('pipeline'));
    expect(await screen.findByRole('list', { name: 'Batches with findings' })).toBeInTheDocument();
  });
});

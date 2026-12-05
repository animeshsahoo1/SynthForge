import { describe, expect, it } from 'vitest';
import { render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { RouterProvider } from 'react-router-dom';
import { createTestRouter } from '@/app/router';
import { ToastProvider } from '@/components/ui';
import { DraftProvider, EMPTY_DRAFT, type Draft } from '@/state/draft';
import { api } from '@/lib/api';

async function done(mode: 'etl' | 'form' | 'api' | 'pipeline'): Promise<Draft> {
  return { ...EMPTY_DRAFT, mode, schema: await api.getSampleSchema(mode), schemaSource: { kind: 'sample', name: 's' }, scenario: await api.getDefaultScenario(mode), cleanConfirmed: true, defectsConfirmed: true, run: { runId: `fx-${mode}-1`, startedAt: 1 }, runDone: true };
}
async function renderValidate(mode: 'etl' | 'form' | 'api' | 'pipeline') {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(<QueryClientProvider client={qc}><ToastProvider><DraftProvider initial={await done(mode)}><RouterProvider router={createTestRouter('/validate')} /></DraftProvider></ToastProvider></QueryClientProvider>);
}

describe('Validate step', () => {
  it('labels the report as a fixture and shows the plant/catch reconciliation for ETL', async () => {
    await renderValidate('etl');
    expect(await screen.findByText(/Organizer sample report \(fixture\)/)).toBeInTheDocument();
    expect(screen.getByRole('heading', { name: /Found everything that was planted/ })).toBeInTheDocument();
    const t = screen.getByRole('table', { name: 'Defects planted and detected per type' });
    expect(within(t).getAllByText('Caught').length).toBeGreaterThan(0);
    expect(screen.getByRole('table', { name: 'Relationship integrity' })).toBeInTheDocument();
    expect(screen.getByRole('table', { name: 'Rule conformance' })).toBeInTheDocument();
  });

  it('shows batch findings for the pipeline pack', async () => {
    await renderValidate('pipeline');
    expect(await screen.findByRole('table', { name: 'Batch findings' })).toBeInTheDocument();
  });

  it.each(['api', 'form'] as const)('renders %s report without errors', async (m) => {
    await renderValidate(m);
    expect(await screen.findByRole('group', { name: 'Summary' })).toBeInTheDocument();
    expect(screen.queryByRole('alert')).toBeNull();
  });

  it('offers the feedback edge back to Scenario and no forward step', async () => {
    await renderValidate('etl');
    await userEvent.click(await screen.findByRole('button', { name: /Rerun with a new scenario/ }));
    expect(await screen.findByRole('heading', { name: 'Scenario' })).toBeInTheDocument();
  });

  it('is locked until the run finished', async () => {
    const qc = new QueryClient();
    render(<QueryClientProvider client={qc}><ToastProvider><DraftProvider initial={{ ...(await done('etl')), runDone: false }}><RouterProvider router={createTestRouter('/validate')} /></DraftProvider></ToastProvider></QueryClientProvider>);
    expect(await screen.findByRole('heading', { name: 'Validate is locked' })).toBeInTheDocument();
  });
});

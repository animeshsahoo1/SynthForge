import { describe, expect, it } from 'vitest';
import { render, screen, within, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { RouterProvider } from 'react-router-dom';
import { createTestRouter } from '@/app/router';
import { ToastProvider } from '@/components/ui';
import { DraftProvider, EMPTY_DRAFT, useDraft } from '@/state/draft';
import { api } from '@/lib/api';

function Probe() { const { draft } = useDraft(); return <output data-testid="probe">{String(draft.defectsConfirmed)}</output>; }
async function renderDefects(mode: 'etl' | 'form' | 'api' | 'pipeline' = 'etl', tweak?: (s: Awaited<ReturnType<typeof api.getDefaultScenario>>) => void) {
  const schema = await api.getSampleSchema(mode);
  const scenario = await api.getDefaultScenario(mode);
  tweak?.(scenario);
  const initial = { ...EMPTY_DRAFT, mode, schema, schemaSource: { kind: 'sample' as const, name: 's' }, cleanConfirmed: true, scenario };
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(<QueryClientProvider client={qc}><ToastProvider><DraftProvider initial={initial}><RouterProvider router={createTestRouter('/defect-preview')} /><Probe /></DraftProvider></ToastProvider></QueryClientProvider>);
}

describe('Defect Preview step', () => {
  it('marks defective cells in red with an icon and an explanatory tooltip', async () => {
    await renderDefects();
    await screen.findByRole('group', { name: 'Planted counts' });
    await waitFor(() => expect(document.querySelector('[data-flag="bad"]')).not.toBeNull());
    const cell = document.querySelector('[data-flag="bad"]') as HTMLElement;
    expect(cell.getAttribute('aria-label')).toMatch(/Bad value .*Expected check/s);
    expect(cell.querySelector('[role=img]')).not.toBeNull();
    cell.focus();
    expect(await screen.findByRole('tooltip')).toHaveTextContent(/Bad:/);
  });

  it('shows planted counts per class', async () => {
    await renderDefects();
    const g = await screen.findByRole('group', { name: 'Planted counts' });
    expect(within(g).getAllByText(/^\d+$/)).toHaveLength(3);
  });

  it('lists defects that have no row as findings', async () => {
    await renderDefects('pipeline');
    expect(await screen.findByRole('table', { name: 'Findings without a row' })).toBeInTheDocument();
  });

  it('filters by class', async () => {
    await renderDefects();
    await screen.findByRole('group', { name: 'Planted counts' });
    await userEvent.selectOptions(screen.getByLabelText('Show class'), 'anomaly');
    await waitFor(() => expect(document.querySelector('[data-flag="bad"]')).toBeNull());
  });

  it('an empty scenario shows the no-defects state', async () => {
    await renderDefects('etl', (s) => { s.defects = []; });
    expect(await screen.findByText('No defects planned')).toBeInTheDocument();
  });

  it('confirms and continues to Generate; offers the edge back to Scenario', async () => {
    await renderDefects('form');
    expect(await screen.findByRole('button', { name: /Change the scenario/ })).toBeInTheDocument();
    const next = screen.getByRole('button', { name: /continue to Generate/ });
    await waitFor(() => expect(next).toBeEnabled());
    await userEvent.click(next);
    expect(await screen.findByRole('heading', { name: 'Generate' })).toBeInTheDocument();
    expect(screen.getByTestId('probe')).toHaveTextContent('true');
  });
});

import { describe, expect, it } from 'vitest';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { RouterProvider } from 'react-router-dom';
import { createTestRouter } from '@/app/router';
import { ToastProvider } from '@/components/ui';
import { DraftProvider, EMPTY_DRAFT, stepCheck, useDraft } from '@/state/draft';
import { api } from '@/lib/api';

async function draftWithSchema(mode: 'etl' | 'form') {
  return { ...EMPTY_DRAFT, mode, schema: await api.getSampleSchema(mode), schemaSource: { kind: 'sample' as const, name: 's' } };
}
function Probe() { const { draft } = useDraft(); return <output data-testid="probe">{String(draft.cleanConfirmed)}|{draft.scenario?.seed ?? 'none'}|{stepCheck('clean-preview', draft).ok ? 'ok' : 'no'}</output>; }
async function renderClean(mode: 'etl' | 'form') {
  const initial = await draftWithSchema(mode);
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(<QueryClientProvider client={qc}><ToastProvider><DraftProvider initial={initial}><RouterProvider router={createTestRouter('/clean-preview')} /><Probe /></DraftProvider></ToastProvider></QueryClientProvider>);
}

describe('Clean Preview step', () => {
  it('shows only valid records per entity and disables Continue while loading', async () => {
    await renderClean('etl');
    expect(screen.getByRole('button', { name: /Looks right/ })).toBeDisabled();
    expect(await screen.findByRole('tab', { name: /customers/ }, { timeout: 10000 })).toBeInTheDocument();
    expect(await screen.findByRole('table', { name: 'Valid sample of suppliers' }, { timeout: 10000 })).toBeInTheDocument();
    expect(document.querySelector('[data-flag]')).toBeNull(); // nothing highlighted: all valid
    expect(screen.getByText('All valid')).toBeInTheDocument();
    expect(screen.getByText('Fixture sample')).toBeInTheDocument();
  });

  it('loads the default scenario so later steps are ready', async () => {
    await renderClean('etl');
    await waitFor(() => expect(screen.getByTestId('probe')).toHaveTextContent('20261125'));
  });

  it('switches entities with tabs', async () => {
    await renderClean('etl');
    await userEvent.click(await screen.findByRole('tab', { name: /orders/ }));
    expect(await screen.findByRole('table', { name: 'Valid sample of orders' })).toBeInTheDocument();
  });

  it('confirming records the confirmation and moves to Scenario', async () => {
    await renderClean('form');
    const cont = await screen.findByRole('button', { name: /Looks right/ });
    await waitFor(() => expect(cont).toBeEnabled());
    await userEvent.click(cont);
    expect(await screen.findByRole('heading', { name: 'Scenario' })).toBeInTheDocument();
    expect(screen.getByTestId('probe')).toHaveTextContent('true|');
  });

  it('renders the relationship view (diagram and table) for relational schemas', async () => {
    await renderClean('etl');
    expect(await screen.findByRole('group', { name: /Entity relationship diagram in Chen notation.*suppliers to products/ })).toBeInTheDocument();
    expect(screen.getByRole('table', { name: 'Relationships' })).toBeInTheDocument();
  });

  it('offers the feedback edge back to Schema', async () => {
    await renderClean('etl');
    await userEvent.click(await screen.findByRole('button', { name: /Fix the schema/ }));
    expect(await screen.findByRole('heading', { name: 'Schema' })).toBeInTheDocument();
  });
});

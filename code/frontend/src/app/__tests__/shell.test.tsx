import { describe, expect, it } from 'vitest';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { RouterProvider } from 'react-router-dom';
import { createTestRouter } from '../router';
import { ToastProvider } from '@/components/ui';
import { DraftProvider, EMPTY_DRAFT, type Draft } from '@/state/draft';

const schema = { schema_id: 's', entities: [{ name: 'orders', primary_key: ['id'], fields: [{ name: 'id', type: 'string' as const }] }], relationships: [], rules: [] };
const scenario = { profileId: 'valid', seed: '1', volume: { orders: 5 }, badPct: 5, anomalyPct: 0, boundaryPct: 0, defects: [], formats: ['csv'], dateFrom: '2026-01-01', dateTo: '2026-02-01' };
const full: Draft = { mode: 'etl', schema, schemaSource: { kind: 'sample', name: 'x' }, scenario, cleanConfirmed: true, defectsConfirmed: true, run: { runId: 'fx-etl-1', startedAt: 1 }, runDone: true };

function renderAt(path: string, initial: Draft = EMPTY_DRAFT) {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={qc}><ToastProvider><DraftProvider initial={initial}><RouterProvider router={createTestRouter(path)} /></DraftProvider></ToastProvider></QueryClientProvider>,
  );
}

describe('shell and journey', () => {
  it('redirects / to the Start step and shows the persistent eight-step indicator', async () => {
    renderAt('/');
    expect(await screen.findByRole('heading', { name: 'Start' })).toBeInTheDocument();
    const nav = screen.getByRole('navigation', { name: 'Journey progress' });
    expect(nav.querySelectorAll('li')).toHaveLength(8);
  });

  it('labels fixture data and the fictional-data guarantee', async () => {
    renderAt('/start');
    expect(await screen.findByText(/not live backend output/i)).toBeInTheDocument();
    expect(screen.getByText(/Fictional data only/i)).toBeInTheDocument();
  });

  it('locks later steps and explains why', async () => {
    renderAt('/scenario');
    expect(await screen.findByRole('heading', { name: 'Scenario is locked' })).toBeInTheDocument();
    expect(screen.getByRole('alert')).toHaveTextContent(/Select a generation mode/);
    expect(screen.getByRole('link', { name: /Go to Start/ })).toBeInTheDocument();
  });

  it('blocks Continue until a mode is chosen, then unlocks Schema', async () => {
    renderAt('/start');
    const cont = await screen.findByRole('button', { name: /Continue to Schema/ });
    expect(cont).toBeDisabled();
    expect(document.getElementById('next-reasons')).toHaveTextContent(/Select a generation mode/);
    await userEvent.click(await screen.findByRole('radio', { name: /Relational ETL/ }));
    await waitFor(() => expect(screen.getByRole('button', { name: /Continue to Schema/ })).toBeEnabled());
    await userEvent.click(screen.getByRole('button', { name: /Continue to Schema/ }));
    expect(await screen.findByRole('heading', { name: 'Schema' })).toBeInTheDocument();
  });

  it('offers the feedback edges on the right steps and preserves state when going back', async () => {
    renderAt('/clean-preview', full);
    expect(await screen.findByRole('button', { name: /Fix the schema/ })).toBeInTheDocument();
    await userEvent.click(screen.getByRole('button', { name: /Fix the schema/ }));
    expect(await screen.findByRole('heading', { name: 'Schema' })).toBeInTheDocument();
    // the step indicator still shows later steps as reachable because the draft is intact
    expect(screen.getByRole('button', { name: /Scenario/ })).not.toHaveAttribute('aria-disabled');
  });

  it('shows the defect-preview and validate feedback edges back to Scenario', async () => {
    const { unmount } = renderAt('/defect-preview', full);
    expect(await screen.findByRole('button', { name: /Change the scenario/ })).toBeInTheDocument();
    unmount();
    renderAt('/validate', full);
    expect(await screen.findByRole('button', { name: /Rerun with a new scenario/ })).toBeInTheDocument();
  });

  it('confirms before changing mode when work exists', async () => {
    renderAt('/start', full);
    await userEvent.click(await screen.findByRole('radio', { name: /API payloads/ }));
    expect(await screen.findByRole('dialog', { name: 'Change mode?' })).toBeInTheDocument();
    await userEvent.click(screen.getByRole('button', { name: 'Change and reset' }));
    await waitFor(() => expect(screen.getByRole('radio', { name: /API payloads/ })).toHaveAttribute('aria-checked', 'true'));
    expect(screen.getByRole('button', { name: /Continue to Schema/ })).toBeEnabled();
  });

  it('shows a not-found page for unknown routes', async () => {
    renderAt('/nope');
    expect(await screen.findByRole('heading', { name: 'Page not found' })).toBeInTheDocument();
  });
});

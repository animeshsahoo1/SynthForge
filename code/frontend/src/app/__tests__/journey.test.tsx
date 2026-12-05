import { describe, expect, it } from 'vitest';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { RouterProvider } from 'react-router-dom';
import { createTestRouter } from '../router';
import { ToastProvider } from '@/components/ui';
import { DraftProvider, EMPTY_DRAFT } from '@/state/draft';

const MODES = [
  ['ETL', /Relational ETL/],
  ['Pipeline', /Streaming pipeline|pipeline/i],
  ['API', /API payloads/],
  ['Web form', /Web form/i],
] as const;

describe('end-to-end journey through all eight steps', () => {
  it.each(MODES)('%s demo workflow', async (_name, modeLabel) => {
    const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(<QueryClientProvider client={qc}><ToastProvider><DraftProvider initial={EMPTY_DRAFT}><RouterProvider router={createTestRouter('/start')} /></DraftProvider></ToastProvider></QueryClientProvider>);
    const click = (name: RegExp | string) => screen.findByRole('button', { name }).then((b) => waitFor(() => expect(b).toBeEnabled()).then(() => userEvent.click(b)));

    await userEvent.click(await screen.findByRole('radio', { name: modeLabel }));
    await click(/Continue to Schema/);
    await userEvent.click(await screen.findByRole('button', { name: 'Load bundled sample' }));
    await click(/Continue to Clean Preview/);
    expect(await screen.findByRole('heading', { name: 'Clean Preview' })).toBeInTheDocument();
    await click(/Looks right/);
    expect(await screen.findByRole('heading', { name: 'Scenario' })).toBeInTheDocument();
    await click(/Continue to Defect Preview/);
    expect(await screen.findByRole('heading', { name: 'Defect Preview' })).toBeInTheDocument();
    await click(/continue to Generate/);
    await userEvent.click(await screen.findByRole('button', { name: 'Start generation' }));
    await waitFor(() => expect(screen.getByRole('button', { name: /View results/ })).toBeEnabled(), { timeout: 15000 });
    await userEvent.click(screen.getByRole('button', { name: /View results/ }));
    expect(await screen.findByRole('heading', { name: 'Results' })).toBeInTheDocument();
    await click(/Continue to Validate/);
    expect(await screen.findByRole('heading', { name: 'Validate' })).toBeInTheDocument();
    expect(await screen.findByRole('group', { name: 'Summary' })).toBeInTheDocument();
  }, 60000);
});

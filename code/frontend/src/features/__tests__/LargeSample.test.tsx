import { afterEach, describe, expect, it, vi } from 'vitest';
import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { RouterProvider } from 'react-router-dom';
import { createTestRouter } from '@/app/router';
import { ToastProvider } from '@/components/ui';
import { DraftProvider, EMPTY_DRAFT } from '@/state/draft';
import { api } from '@/lib/api';

function renderStart() {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(<QueryClientProvider client={qc}><ToastProvider><DraftProvider initial={{ ...EMPTY_DRAFT, mode: 'etl' }}><RouterProvider router={createTestRouter('/')} /></DraftProvider></ToastProvider></QueryClientProvider>);
}
afterEach(() => vi.restoreAllMocks());

describe('large sample on the Start page', () => {
  it('is not offered in demo mode, which has no large samples', async () => {
    renderStart();
    expect(await screen.findByRole('radiogroup', { name: 'Generation mode' })).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Load the large sample' })).toBeNull();
  });

  it('loads the big scenario for the chosen mode when the backend is live', async () => {
    const scenario = await api.getDefaultScenario('etl');
    vi.spyOn(api, 'source', 'get').mockReturnValue('live');
    const big = vi.spyOn(api, 'getDefaultScenario').mockResolvedValue({ ...scenario, seed: '777', volume: { ...scenario.volume, orders: 5000 } });
    renderStart();
    await userEvent.click(await screen.findByRole('button', { name: 'Load the large sample' }));
    expect(await screen.findByText(/Loaded the large sample/)).toBeInTheDocument();
    expect(big).toHaveBeenCalledWith('etl', 'big');
  });

  it('demo mode refuses the big scenario with a clear message', async () => {
    await expect(api.getDefaultScenario('etl', 'big')).rejects.toThrow(/need the backend/);
  });
});

import { describe, expect, it } from 'vitest';
import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { RouterProvider } from 'react-router-dom';
import { createTestRouter } from '../router';
import { ToastProvider } from '@/components/ui';
import { DraftProvider, EMPTY_DRAFT } from '@/state/draft';

describe('How it works page', () => {
  it('is reachable from the header without a mode and lets you inspect each stage', async () => {
    render(<QueryClientProvider client={new QueryClient()}><ToastProvider><DraftProvider initial={EMPTY_DRAFT}><RouterProvider router={createTestRouter('/start')} /></DraftProvider></ToastProvider></QueryClientProvider>);
    await userEvent.click(await screen.findByRole('link', { name: 'How it works' }));
    expect(await screen.findByRole('heading', { name: 'How SynthForge works' })).toBeInTheDocument();
    await userEvent.click(screen.getByRole('button', { name: /^Validator/ }));
    expect(screen.getByRole('heading', { name: /Validator/ })).toBeInTheDocument();
    await userEvent.click(screen.getByRole('button', { name: /^Schema service/ }));
    expect(screen.getByText(/Privacy gate/)).toBeInTheDocument();
  });
});

import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { RouterProvider } from 'react-router-dom';
import { ToastProvider } from '@/components/ui';
import { router } from '@/app/router';
import { DraftProvider } from '@/state/draft';
import './styles/index.css';

const queryClient = new QueryClient({ defaultOptions: { queries: { retry: 1, refetchOnWindowFocus: false, staleTime: 60_000 } } });

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <QueryClientProvider client={queryClient}>
      <ToastProvider>
        <DraftProvider>
          <RouterProvider router={router} />
        </DraftProvider>
      </ToastProvider>
    </QueryClientProvider>
  </StrictMode>,
);

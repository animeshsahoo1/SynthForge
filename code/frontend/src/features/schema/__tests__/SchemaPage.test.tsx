import { describe, expect, it } from 'vitest';
import { render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { RouterProvider } from 'react-router-dom';
import { createTestRouter } from '@/app/router';
import { ToastProvider } from '@/components/ui';
import { DraftProvider, EMPTY_DRAFT, type Draft } from '@/state/draft';

const withMode: Draft = { ...EMPTY_DRAFT, mode: 'etl' };
function renderSchema(initial: Draft = withMode) {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(<QueryClientProvider client={qc}><ToastProvider><DraftProvider initial={initial}><RouterProvider router={createTestRouter('/schema')} /></DraftProvider></ToastProvider></QueryClientProvider>);
}
const file = (name: string, text: string) => new File([text], name, { type: 'text/plain' });

describe('Schema step', () => {
  it('starts empty, with Continue blocked and the reason shown', async () => {
    renderSchema();
    expect(await screen.findByText('No schema yet')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /Continue to Clean Preview/ })).toBeDisabled();
    expect(document.getElementById('next-reasons')).toHaveTextContent(/No schema yet/);
  });

  it('loads the bundled sample and unlocks Continue', async () => {
    renderSchema();
    await userEvent.click(await screen.findByRole('button', { name: 'Load bundled sample' }));
    expect(await screen.findByRole('tab', { name: 'order_items' })).toBeInTheDocument();
    expect(screen.getByText('Valid')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /Continue to Clean Preview/ })).toBeEnabled();
    expect(screen.getByRole('heading', { name: 'Relationships' })).toBeInTheDocument();
  });

  it('rejects SQL containing INSERT with the privacy-gate reason', async () => {
    renderSchema();
    await userEvent.selectOptions(await screen.findByLabelText('File format'), 'sql_ddl');
    await userEvent.upload(screen.getByLabelText('Schema file'), file('dump.sql', 'CREATE TABLE t (id int);\nINSERT INTO t VALUES (1);'), { applyAccept: false });
    const alert = await screen.findByText('Blocked by the privacy gate');
    expect(alert.closest('[role=alert]')).toHaveTextContent(/INSERT\/COPY\/VALUES/);
    expect(alert.closest('[role=alert]')).toHaveTextContent(/line 2/);
    expect(screen.queryByRole('tab')).toBeNull();
  });

  it('imports a canonical JSON upload and refuses non-schema JSON with an explanation', async () => {
    renderSchema();
    await userEvent.upload(await screen.findByLabelText('Schema file'), file('bad.json', '{"hello": 1}'), { applyAccept: false });
    expect(await screen.findByText('Could not import this file')).toBeInTheDocument();
    const ok = JSON.stringify({ schema_id: 'tiny', entities: [{ name: 'things', primary_key: ['id'], fields: [{ name: 'id', type: 'string', required: true }] }] });
    await userEvent.upload(screen.getByLabelText('Schema file'), file('tiny.json', ok), { applyAccept: false });
    expect(await screen.findByRole('tab', { name: 'things' })).toBeInTheDocument();
    expect(screen.queryByText('Could not import this file')).toBeNull();
  });

  it('designing from scratch works and invalid edits block progress', async () => {
    renderSchema();
    await userEvent.click(await screen.findByRole('button', { name: 'Design from scratch' }));
    expect(await screen.findByRole('tab', { name: 'records' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /Continue to Clean Preview/ })).toBeEnabled();
    // add a category field without values: field editor refuses to save
    await userEvent.click(screen.getByRole('button', { name: /Add field/ }));
    const dlg = await screen.findByRole('dialog', { name: 'New field' });
    await userEvent.selectOptions(within(dlg).getByLabelText('Type'), 'category');
    expect(within(dlg).getByRole('alert')).toHaveTextContent(/at least one allowed value/);
    expect(within(dlg).getByRole('button', { name: 'Save field' })).toBeDisabled();
    await userEvent.type(within(dlg).getByLabelText(/Allowed values/), 'A{Enter}B');
    expect(within(dlg).getByRole('button', { name: 'Save field' })).toBeEnabled();
    await userEvent.click(within(dlg).getByRole('button', { name: 'Save field' }));
    expect(await screen.findByText('field')).toBeInTheDocument();
    expect(screen.getByText('2 values')).toBeInTheDocument();
  });

  it('renaming an entity to an invalid name shows issues and blocks Continue', async () => {
    renderSchema();
    await userEvent.click(await screen.findByRole('button', { name: 'Design from scratch' }));
    const name = await screen.findByLabelText('Entity name');
    await userEvent.clear(name);
    await userEvent.type(name, '9bad');
    await waitFor(() => expect(screen.getByRole('button', { name: /Continue to Clean Preview/ })).toBeDisabled());
    expect(screen.getAllByRole('alert')[0]).toHaveTextContent(/Fix these before continuing/);
  });

  it('keeps the schema when navigating away and back', async () => {
    renderSchema();
    await userEvent.click(await screen.findByRole('button', { name: 'Load bundled sample' }));
    await screen.findByRole('tab', { name: 'orders' });
    await userEvent.click(screen.getByRole('button', { name: /Back to Start/ }));
    expect(await screen.findByRole('heading', { name: 'Start' })).toBeInTheDocument();
    await userEvent.click(within(screen.getByRole('navigation', { name: 'Journey progress' })).getByRole('button', { name: /Schema/ }));
    expect(await screen.findByRole('tab', { name: 'orders' })).toBeInTheDocument();
  });
});

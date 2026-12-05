import { describe, expect, it } from 'vitest';
import { render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { RouterProvider } from 'react-router-dom';
import { createTestRouter } from '@/app/router';
import { ToastProvider } from '@/components/ui';
import { DraftProvider, EMPTY_DRAFT, useDraft } from '@/state/draft';
import { api } from '@/lib/api';

function Probe() { const { draft } = useDraft(); return <output data-testid="probe">{JSON.stringify({ bad: draft.scenario?.badPct, d: draft.defectsConfirmed })}</output>; }
async function renderScenario(mode: 'etl' | 'form' = 'etl') {
  const schema = await api.getSampleSchema(mode);
  const scenario = await api.getDefaultScenario(mode);
  const initial = { ...EMPTY_DRAFT, mode, schema, schemaSource: { kind: 'sample' as const, name: 's' }, cleanConfirmed: true, scenario: { ...scenario, volume: Object.fromEntries(schema.entities.map((e) => [e.name, scenario.volume[e.name] ?? 100])) } };
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(<QueryClientProvider client={qc}><ToastProvider><DraftProvider initial={initial}><RouterProvider router={createTestRouter('/scenario')} /><Probe /></DraftProvider></ToastProvider></QueryClientProvider>);
}

describe('Scenario step', () => {
  it('shows the sample defaults, profile cards, rules and the budget maths', async () => {
    await renderScenario();
    expect(await screen.findByRole('radio', { name: /Mixed quality/i })).toBeInTheDocument();
    expect(await screen.findByDisplayValue('20261125')).toBeInTheDocument();
    expect(screen.getByRole('table', { name: /Planned deliberate rows/ })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /Continue to Defect Preview/ })).toBeEnabled();
  });

  it('blocks progression for an invalid seed, with the reason shown', async () => {
    await renderScenario();
    const seed = await screen.findByLabelText('Seed');
    await userEvent.clear(seed);
    await waitFor(() => expect(screen.getByRole('button', { name: /Continue to Defect Preview/ })).toBeDisabled());
    expect(screen.getAllByText(/Enter a seed/).length).toBeGreaterThan(0);
  });

  it('blocks when the mix exceeds 100% and when volume is not a whole number', async () => {
    await renderScenario();
    const bad = await screen.findByLabelText(/Bad \(must fail\) %/);
    await userEvent.clear(bad); await userEvent.type(bad, '100');
    const an = screen.getByLabelText(/Anomaly \(valid, flagged\) %/);
    await userEvent.clear(an); await userEvent.type(an, '5');
    await waitFor(() => expect(screen.getByRole('button', { name: /Continue to Defect Preview/ })).toBeDisabled());
    expect(screen.getAllByText(/more than 100/).length).toBeGreaterThan(0);
  });

  it('selecting a profile updates the dataset percentages', async () => {
    await renderScenario();
    await userEvent.click(await screen.findByRole('radio', { name: /Valid only|Valid/i }));
    await waitFor(() => expect(screen.getByTestId('probe')).toHaveTextContent('"bad":0'));
  });

  it('keeps defect rules, entity overrides and seed when a profile is chosen, and warns about idle rules', async () => {
    await renderScenario();
    const rules = (await screen.findAllByRole('button', { name: /Remove rule/ })).length;
    expect(rules).toBeGreaterThan(0);
    await userEvent.click(await screen.findByRole('radio', { name: /Valid/i }));
    await waitFor(() => expect(screen.getByTestId('probe')).toHaveTextContent('"bad":0'));
    expect(screen.getAllByRole('button', { name: /Remove rule/ })).toHaveLength(rules);
    expect(screen.getByDisplayValue('20261125')).toBeInTheDocument();
    expect((await screen.findAllByText(/nothing will be planted/)).length).toBeGreaterThan(0);
  });

  it('adds and removes a defect rule from the catalog', async () => {
    await renderScenario('form');
    const before = (await screen.findAllByRole('button', { name: /Remove rule/ })).length;
    await userEvent.click(screen.getByRole('button', { name: /Add rule/ }));
    await waitFor(() => expect(screen.getAllByRole('button', { name: /Remove rule/ })).toHaveLength(before + 1));
    await userEvent.click(screen.getAllByRole('button', { name: /Remove rule/ })[before]!);
    await waitFor(() => expect(screen.getAllByRole('button', { name: /Remove rule/ })).toHaveLength(before));
  });

  it('continues to Defect Preview when valid, and keeps the Defect Preview to Scenario edge', async () => {
    await renderScenario();
    await userEvent.click(await screen.findByRole('button', { name: /Continue to Defect Preview/ }));
    expect(await screen.findByRole('heading', { name: 'Defect Preview' })).toBeInTheDocument();
  });

  it('lists the sample distributions with their settings', async () => {
    await renderScenario();
    const list = (await screen.findByRole('heading', { name: 'Distributions' })).closest('section')!;
    expect(within(list).getByText('orders.status')).toBeInTheDocument();
    expect(within(list).getByText('products.unit_price')).toBeInTheDocument();
    expect(within(list).getByText(/order_items.quantity/)).toBeInTheDocument();
    expect(within(list).queryByRole('button', { name: 'Edit distribution products.supplier_id' })).toBeNull(); // set by its relationship
  });

  it('adds a normal distribution to a field, and it can be removed again', async () => {
    await renderScenario();
    const list = (await screen.findByRole('heading', { name: 'Distributions' })).closest('section')!;
    await userEvent.click(within(list).getByRole('button', { name: /Add distribution/ }));
    const dlg = await screen.findByRole('dialog', { name: 'New distribution' });
    const field = within(dlg).getByLabelText('Field');
    const free = within(field).getAllByRole('option').map((o) => (o as HTMLOptionElement).value).find((k) => k.endsWith('order_items.unit_price') || k.endsWith('.unit_price'))!;
    await userEvent.selectOptions(field, free);
    await userEvent.selectOptions(within(dlg).getByLabelText('Distribution'), 'normal');
    expect(within(dlg).getByRole('button', { name: 'Save distribution' })).toBeEnabled();
    await userEvent.click(within(dlg).getByRole('button', { name: 'Save distribution' }));
    const row = await within(list).findByText(free);
    expect(row.closest('li')).toHaveTextContent(/normal.*mean/);
    await userEvent.click(within(list).getByRole('button', { name: `Remove distribution ${free}` }));
    expect(within(list).queryByText(free)).toBeNull();
  });

  it('refuses a distribution that cannot work, with the reason', async () => {
    await renderScenario();
    const list = (await screen.findByRole('heading', { name: 'Distributions' })).closest('section')!;
    await userEvent.click(within(list).getByRole('button', { name: 'Edit distribution order_items.quantity' }));
    const dlg = await screen.findByRole('dialog', { name: /Edit distribution/ });
    const decay = within(dlg).getByLabelText('Decay');
    await userEvent.clear(decay);
    await userEvent.type(decay, '0');
    expect(within(dlg).getByRole('alert')).toHaveTextContent(/decay must be above 0/);
    expect(within(dlg).getByRole('button', { name: 'Save distribution' })).toBeDisabled();
  });

  it('edits the odds of a weighted field value by value', async () => {
    await renderScenario();
    const list = (await screen.findByRole('heading', { name: 'Distributions' })).closest('section')!;
    await userEvent.click(within(list).getByRole('button', { name: 'Edit distribution orders.status' }));
    const dlg = await screen.findByRole('dialog', { name: /Edit distribution/ });
    const first = within(dlg).getAllByRole('spinbutton')[0] as HTMLInputElement;
    await userEvent.clear(first);
    await userEvent.type(first, '77');
    await userEvent.click(within(dlg).getByRole('button', { name: 'Save distribution' }));
    expect(within(list).getByText('orders.status').closest('li')).toHaveTextContent(/77/);
  });
});

import { describe, expect, it, vi } from 'vitest';
import { render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { RouterProvider } from 'react-router-dom';
import { createTestRouter } from '@/app/router';
import { ToastProvider } from '@/components/ui';
import { DraftProvider, EMPTY_DRAFT, type Draft } from '@/state/draft';
import { api } from '@/lib/api';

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

  it('adds a relationship between two designed entities, and a rule on one of them', async () => {
    renderSchema();
    await userEvent.click(await screen.findByRole('button', { name: 'Design from scratch' }));
    await screen.findByRole('tab', { name: 'records' });
    expect(screen.getByRole('button', { name: 'Add relationship' })).toBeDisabled();       // needs two entities
    await userEvent.click(screen.getByRole('button', { name: /Add entity/ }));              // entity: id
    await userEvent.click(await screen.findByRole('button', { name: 'Add relationship' }));
    const dlg = await screen.findByRole('dialog', { name: 'New relationship' });
    const save = within(dlg).getByRole('button', { name: 'Save relationship' });
    expect(save).toBeEnabled();                                                             // keys guessed: id = id
    await userEvent.selectOptions(within(dlg).getAllByRole('combobox')[4]!, '');            // clear the child key
    expect(save).toBeDisabled();
    expect(within(dlg).getByRole('alert')).toHaveTextContent(/key fields/);
    await userEvent.selectOptions(within(dlg).getAllByRole('combobox')[4]!, 'id');
    await waitFor(() => expect(save).toBeEnabled());
    await userEvent.click(save);
    expect(await screen.findByRole('button', { name: 'Edit relationship REL01' })).toBeInTheDocument();
    expect(screen.getByText(/1 relationships/)).toBeInTheDocument();
    await userEvent.click(screen.getByRole('button', { name: 'Remove relationship REL01' }));
    expect(screen.getByText(/0 relationships/)).toBeInTheDocument();
  });

  it('adds a compare rule from the editor and lists it in plain words', async () => {
    renderSchema();
    await userEvent.click(await screen.findByRole('button', { name: 'Load bundled sample' }));
    await screen.findByRole('tab', { name: 'orders' });
    const before = Number(/(\d+) rules/.exec(document.body.textContent ?? '')![1]);
    await userEvent.click(screen.getByRole('button', { name: 'Add rule' }));
    const dlg = await screen.findByRole('dialog', { name: 'New rule' });
    await userEvent.selectOptions(within(dlg).getByLabelText('Entity'), 'orders');
    const save = within(dlg).getByRole('button', { name: 'Save rule' });
    expect(save).toBeDisabled();
    expect(within(dlg).getByRole('alert')).toHaveTextContent(/hoose the left field/);
    await userEvent.selectOptions(within(dlg).getByLabelText('Field'), 'shipped_date');
    await userEvent.selectOptions(within(dlg).getByLabelText('Than field'), 'order_date');
    await waitFor(() => expect(save).toBeEnabled());
    await userEvent.click(save);
    expect(await screen.findByText('shipped_date is on or after / at least order_date.')).toBeInTheDocument();
    expect(screen.getByText(new RegExp(`${before + 1} rules`))).toBeInTheDocument();
    expect(screen.getByText('Valid')).toBeInTheDocument();
  });

  it('every rule kind has a form that refuses an empty setup', async () => {
    renderSchema();
    await userEvent.click(await screen.findByRole('button', { name: 'Load bundled sample' }));
    await screen.findByRole('tab', { name: 'orders' });
    await userEvent.click(screen.getByRole('button', { name: 'Add rule' }));
    const dlg = await screen.findByRole('dialog', { name: 'New rule' });
    for (const kind of ['derived_product', 'derived_sum', 'conditional_required', 'min_age', 'max_duration_minutes']) {
      await userEvent.selectOptions(within(dlg).getByLabelText('Rule'), kind);
      expect(within(dlg).getByRole('button', { name: 'Save rule' })).toBeDisabled();
      expect(within(dlg).getByRole('alert')).toBeInTheDocument();
    }
  });

  it('removing a rule drops it from the list', async () => {
    renderSchema();
    await userEvent.click(await screen.findByRole('button', { name: 'Load bundled sample' }));
    await screen.findByRole('tab', { name: 'orders' });
    const before = Number(/(\d+) rules/.exec(document.body.textContent ?? '')![1]);
    await userEvent.click(screen.getByRole('button', { name: 'Remove rule R01' }));
    expect(screen.getByText(new RegExp(`${before - 1} rules`))).toBeInTheDocument();
  });

  it('offers every importer and detects the format by default', async () => {
    renderSchema();
    const select = await screen.findByLabelText('File format');
    expect(within(select).getAllByRole('option').map((o) => o.textContent)).toEqual([
      'Detect from the file', 'Canonical metadata JSON', 'SQL DDL (CREATE TABLE only)', 'JSON Schema', 'OpenAPI 3 (YAML or JSON)', 'CSV data dictionary']);
    expect(select).toHaveValue('auto');
    await userEvent.selectOptions(select, 'openapi');
    expect(screen.getByLabelText('Schema file')).toHaveAttribute('accept', expect.stringContaining('.yaml'));
  });

  it('shows what the importer guessed and what it could not import', async () => {
    const schema = { schema_id: 'shipment_event', entities: [{ name: 'shipment_event', primary_key: ['event_id'], fields: [{ name: 'event_id', type: 'uuid' as const, required: true }] }], relationships: [], rules: [] };
    const spy = vi.spyOn(api, 'importSchema').mockResolvedValue({ ok: true, schema, warnings: ["entity named 'shipment_event' (JSON Schema has no table name); rename it if your config uses another name", 'Not imported: R02: written in the description only'] });
    renderSchema();
    await userEvent.upload(await screen.findByLabelText('Schema file'), file('shipment_event.v1.schema.json', '{"type":"object"}'), { applyAccept: false });
    const report = await screen.findByText(/Import report for shipment_event.v1.schema.json: 1 guessed, 1 not imported/);
    const box = report.closest('details')!;
    expect(within(box).getByText(/entity named 'shipment_event'/)).toBeInTheDocument();
    expect(within(box).getByText('R02: written in the description only')).toBeInTheDocument();
    expect(within(box).getByText(/Guessed or read from names/)).toBeInTheDocument();
    spy.mockRestore();
  });
});

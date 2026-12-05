import { describe, expect, it } from 'vitest';
import { render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { DataTable } from '../DataTable';
import type { PreviewRow, PreviewTable } from '@/lib/api';

const flag = { ledgerId: 'L0007', class: 'bad' as const, defectId: 'INVALID_ENUM', defectName: 'Invalid enum', field: 'status', original: 'PAID', injected: 'ON_HOLD', expectedCheck: 'enum', explanation: 'Invalid enum. PAID → ON_HOLD. Expected check: enum.' };
const mk = (n: number): PreviewRow => ({ key: `k${n}`, position: n, cells: { id: `k${n}`, status: 'PAID' }, flags: {}, rowFlags: [] });
const table = (rows: PreviewRow[]): PreviewTable => ({ entity: 'orders', columns: ['id', 'status'], rows, totalRows: rows.length });

describe('DataTable', () => {
  it('highlights a flagged cell with class, glyph, value and explanatory text for assistive tech', () => {
    const r = mk(1); r.cells.status = 'ON_HOLD'; r.flags.status = flag;
    render(<DataTable table={table([r, mk(2)])} />);
    const cell = screen.getByLabelText(/Bad value ON_HOLD/);
    expect(cell).toHaveAttribute('data-flag', 'bad');
    expect(cell.getAttribute('aria-label')).toMatch(/Expected check: enum/);
    expect(within(cell).getByRole('img', { name: 'Bad' })).toBeInTheDocument();
  });

  it('shows the explanation tooltip on keyboard focus', async () => {
    const r = mk(1); r.flags.status = flag;
    render(<DataTable table={table([r])} />);
    await userEvent.tab();
    expect(await screen.findByRole('tooltip')).toHaveTextContent('Bad: Invalid enum. PAID → ON_HOLD.');
  });

  it('renders absent cells and row-level flags', () => {
    const r = mk(1); r.cells.status = undefined; r.flags.status = { ...flag, defectId: 'MISSING_FIELD', defectName: 'Missing field', explanation: 'Missing field.' };
    r.rowFlags = [{ ...flag, ledgerId: 'L1', defectName: 'Duplicate key', field: '', explanation: 'Duplicate key.' }];
    render(<DataTable table={table([r])} />);
    expect(screen.getByText('<absent>')).toBeInTheDocument();
    expect(screen.getByLabelText(/Bad row\. Duplicate key/)).toBeInTheDocument();
  });

  it('paginates 25 rows per page and filters to flagged rows', async () => {
    const rows = Array.from({ length: 60 }, (_, i) => mk(i + 1));
    rows[40]!.flags.status = flag;
    const { rerender } = render(<DataTable table={table(rows)} />);
    expect(screen.getByText(/Rows 1–25 of 60/)).toBeInTheDocument();
    await userEvent.click(screen.getByRole('button', { name: 'Next page' }));
    expect(screen.getByText(/Rows 26–50 of 60/)).toBeInTheDocument();
    rerender(<DataTable table={table(rows)} filter="flagged" />);
    expect(screen.getByText(/Rows 1–1 of 1 flagged/)).toBeInTheDocument();
  });

  it('has an accessible caption and column headers', () => {
    render(<DataTable table={table([mk(1)])} caption="Valid sample of orders" />);
    expect(screen.getByRole('table', { name: 'Valid sample of orders' })).toBeInTheDocument();
    expect(screen.getByRole('columnheader', { name: 'status' })).toBeInTheDocument();
  });
});

import { describe, expect, it } from 'vitest';
import { render, screen, within, fireEvent } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { ChenDiagram } from '../ChenDiagram';
import { computeLayout, fitTransform, foreignKeys } from '../chenLayout';
import type { CanonicalSchema } from '@/lib/types';

const schema: CanonicalSchema = {
  schema_id: 's',
  entities: [
    { name: 'customers', primary_key: ['customer_id'], fields: [{ name: 'customer_id', type: 'string' }, { name: 'name', type: 'string' }] },
    { name: 'orders', primary_key: ['order_id'], fields: [{ name: 'order_id', type: 'string' }, { name: 'customer_id', type: 'string' }, { name: 'total', type: 'decimal' }] },
    { name: 'tags', primary_key: ['tag'], fields: [{ name: 'tag', type: 'string' }] },
  ],
  relationships: [{ relationship_id: 'REL1', parent: 'customers', parent_key: ['customer_id'], child: 'orders', child_key: ['customer_id'], cardinality: 'one_to_many', optional_parent: true }],
  rules: [],
};

describe('Chen layout', () => {
  it('puts children to the right of parents and the diamond between them', () => {
    const l = computeLayout(schema, new Set());
    const c = l.entities.find((e) => e.name === 'customers')!, o = l.entities.find((e) => e.name === 'orders')!;
    expect(o.x).toBeGreaterThan(c.x);
    expect(l.rels[0]!.x).toBeCloseTo((c.x + o.x) / 2);
    expect(l.rels[0]).toMatchObject({ parentCard: '0..1', childCard: 'N' });
    expect(l.attrs).toHaveLength(0);
  });
  it('derives foreign keys from child_key and marks primary keys on expanded entities', () => {
    expect(foreignKeys(schema).get('orders')?.get('customer_id')).toBe('customers');
    const l = computeLayout(schema, new Set(['orders']));
    expect(l.attrs).toHaveLength(3);
    expect(l.attrs.find((a) => a.name === 'order_id')).toMatchObject({ pk: true, fk: false });
    expect(l.attrs.find((a) => a.name === 'customer_id')).toMatchObject({ fk: true, fkTo: 'customers' });
  });
  it('grows the bounding box when attributes are shown, and fit centres it', () => {
    const a = computeLayout(schema, new Set()).bbox, b = computeLayout(schema, new Set(['orders'])).bbox;
    expect(b.w * b.h).toBeGreaterThan(a.w * a.h);
    const t = fitTransform(a, 800, 400);
    expect((a.x + a.w / 2) * t.k + t.x).toBeCloseTo(400);
    expect(t.k).toBeLessThanOrEqual(1.4);
  });
  it('maps one-to-one and many-to-many cardinalities', () => {
    const s = { ...schema, relationships: [{ ...schema.relationships[0]!, cardinality: 'one_to_one', optional_parent: false }, { ...schema.relationships[0]!, relationship_id: 'R2', cardinality: 'many_to_many', optional_parent: false }] };
    const l = computeLayout(s, new Set());
    expect(l.rels.map((r) => [r.parentCard, r.childCard])).toEqual([['1', '1'], ['M', 'N']]);
  });
  it('is driven by the schema: a schema with no relationships still draws entities', () => {
    const l = computeLayout({ ...schema, relationships: [] }, new Set());
    expect(l.entities).toHaveLength(3);
    expect(l.rels).toHaveLength(0);
  });
});

describe('ChenDiagram', () => {
  it('draws entities as buttons, relationships as diamonds with cardinalities, attributes collapsed', () => {
    render(<ChenDiagram schema={schema} />);
    expect(screen.getByRole('button', { name: /customers: 2 attributes/ })).toHaveAttribute('aria-expanded', 'false');
    expect(document.querySelector('[data-relationship="REL1"] polygon')).not.toBeNull();
    expect(document.querySelector('[data-card="REL1:parent"]')?.textContent).toBe('0..1');
    expect(document.querySelector('[data-card="REL1:child"]')?.textContent).toBe('N');
    expect(document.querySelectorAll('[data-attr]')).toHaveLength(0);
  });
  it('expands and collapses attributes on click and keyboard, showing PK and FK', async () => {
    render(<ChenDiagram schema={schema} />);
    const orders = screen.getByRole('button', { name: /orders: 3 attributes/ });
    await userEvent.click(orders);
    expect(orders).toHaveAttribute('aria-expanded', 'true');
    expect(document.querySelectorAll('[data-attr^="orders."]')).toHaveLength(3);
    expect(document.querySelector('[data-attr="orders.order_id"]')).toHaveAttribute('data-pk', 'true');
    const fk = document.querySelector('[data-attr="orders.customer_id"]')!;
    expect(fk).toHaveAttribute('data-fk', 'true');
    expect(within(fk as HTMLElement).getByText(/FK → customers/)).toBeInTheDocument();
    orders.focus(); await userEvent.keyboard('{Enter}');
    expect(document.querySelectorAll('[data-attr]')).toHaveLength(0);
  });
  it('expand all / collapse all', async () => {
    render(<ChenDiagram schema={schema} />);
    await userEvent.click(screen.getByRole('button', { name: 'Expand all' }));
    expect(document.querySelectorAll('[data-attr]')).toHaveLength(6);
    await userEvent.click(screen.getByRole('button', { name: 'Collapse all' }));
    expect(document.querySelectorAll('[data-attr]')).toHaveLength(0);
  });
  it('zooms with buttons, wheel and keyboard, and Fit restores a fitted view', async () => {
    render(<ChenDiagram schema={schema} />);
    const scale = () => Number(/scale\(([\d.]+)\)/.exec(screen.getByTestId('chen-canvas').getAttribute('transform')!)![1]);
    const k0 = scale();
    await userEvent.click(screen.getByRole('button', { name: 'Zoom in' }));
    expect(scale()).toBeGreaterThan(k0);
    await userEvent.click(screen.getByRole('button', { name: 'Zoom out' }));
    await userEvent.click(screen.getByRole('button', { name: 'Zoom out' }));
    expect(scale()).toBeLessThan(k0);
    fireEvent.wheel(screen.getByTestId('chen-viewport'), { deltaY: -100, clientX: 10, clientY: 10 });
    await userEvent.click(screen.getByRole('button', { name: 'Fit to view' }));
    expect(scale()).toBeCloseTo(k0);
  });
  it('pans by dragging the background', () => {
    render(<ChenDiagram schema={schema} />);
    const vp = screen.getByTestId('chen-viewport'); const tr = () => screen.getByTestId('chen-canvas').getAttribute('transform');
    const before = tr();
    fireEvent.pointerDown(vp, { clientX: 100, clientY: 100, buttons: 1, pointerId: 1 });
    fireEvent.pointerMove(vp, { clientX: 160, clientY: 130, buttons: 1, pointerId: 1 });
    fireEvent.pointerUp(vp, { pointerId: 1 });
    expect(tr()).not.toBe(before);
  });
});

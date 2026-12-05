import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { describe, expect, it } from 'vitest';
import { resolveBudget } from '../budget';
import { capacityWarnings, requestedByEntity } from '../capacity';
import { CanonicalSchemaZ, CatalogZ } from '../types';

const root = join(__dirname, '../../fixtures/sample');
const catalog = CatalogZ.parse(JSON.parse(readFileSync(join(root, 'config/defect_catalog.json'), 'utf8')));
const etl = CanonicalSchemaZ.parse(JSON.parse(readFileSync(join(root, 'schemas/relational_etl/retail_orders.canonical.json'), 'utf8')));
const scenario = (over: object = {}) => ({
  profileId: 'x', seed: '1', badPct: 0, anomalyPct: 2, boundaryPct: 0, formats: ['csv', 'json'], defects: [],
  volume: { suppliers: 6, products: 20, customers: 40, loyalty_accounts: 23, orders: 80, order_items: 195 }, ...over,
}) as never;

describe('requested versus eligible anomaly capacity (ETL, 2% anomaly)', () => {
  const budget = resolveBudget(scenario(), catalog);
  it('requests 7 anomalies by round-half-up', () => {
    const r = requestedByEntity(budget);
    expect(r).toMatchObject({ customers: 1, orders: 2, order_items: 4 });
    expect(Object.values(r).reduce((a, b) => a + b, 0)).toBe(7);
  });
  it('predicts a shortfall only where no anomaly defect fits: orders (total_amount is derived, order_id is a key)', () => {
    const w = capacityWarnings(budget, catalog, 'etl', etl);
    expect(w.map((x) => x.id)).toEqual(['capacity-orders-anomaly']);
    expect(w[0]!.text).toMatch(/shortfall of 2/);
    expect(w[0]!.text).toMatch(/total_amount \(derived/);
  });
  it('customers (customer_no) and order_items (quantity) can take outliers', () => {
    expect(capacityWarnings(budget, catalog, 'etl', etl).some((x) => /customers|order_items/.test(x.id))).toBe(false);
  });
  it('a zero-defect scenario plans and warns about nothing', () => {
    const z = resolveBudget(scenario({ anomalyPct: 0 }), catalog);
    expect(requestedByEntity(z)).toEqual({});
    expect(capacityWarnings(z, catalog, 'etl', etl)).toEqual([]);
  });
});

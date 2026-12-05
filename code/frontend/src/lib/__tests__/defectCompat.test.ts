import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { describe, expect, it } from 'vitest';
import { applicableFields, defectsFor, fieldsFor, modesOf, targetsField } from '../defectCompat';
import { CanonicalSchemaZ, CatalogZ } from '../types';

const root = join(__dirname, '../../fixtures/sample');
const catalog = CatalogZ.parse(JSON.parse(readFileSync(join(root, 'config/defect_catalog.json'), 'utf8')));
const etl = CanonicalSchemaZ.parse(JSON.parse(readFileSync(join(root, 'schemas/relational_etl/retail_orders.canonical.json'), 'utf8')));
const ids = (mode: 'etl' | 'pipeline' | 'api' | 'form', entity: string) => defectsFor(catalog, mode, etl, entity).map((d) => d.defect_id);
const spec = (id: string) => catalog.defects.find((d) => d.defect_id === id)!;

describe('defect compatibility (derived from the catalog)', () => {
  it('uses the full shared catalog of 30 defects with exact ids', () => {
    expect(catalog.defects).toHaveLength(30);
    expect(new Set(catalog.defects.map((d) => d.class))).toEqual(new Set(['bad', 'anomaly', 'boundary_valid']));
    expect(catalog.defects.some((d) => d.defect_id === 'MALFORMED_JSON')).toBe(true);
  });
  it('keeps API-only defects out of ETL, and batch defects out of everything but pipeline', () => {
    expect(ids('etl', 'orders')).not.toContain('MALFORMED_JSON');
    expect(ids('etl', 'orders')).not.toContain('MISSING_BATCH');
    expect(modesOf(spec('IDEMPOTENCY_REPLAY'))).toEqual(['api']);
    expect(modesOf(spec('MISSING_BATCH'))).toEqual(['pipeline']);
    expect(modesOf(spec('ARRAY_DUPLICATE_ITEMS'))).toEqual(['api']);
    expect(modesOf(spec('DUPLICATE_RECORD'))).not.toContain('api');
    expect(modesOf(spec('BOUNDARY_VALUE'))).toHaveLength(4);
    expect(modesOf(spec('NULL_VALUE'))).toHaveLength(4);
    expect(ids('api', 'orders')).not.toContain('DUPLICATE_RECORD');
  });
  it('offers field defects only for fields of a fitting type', () => {
    const items = etl.entities.find((e) => e.name === 'order_items')!;
    const outliers = fieldsFor(spec('VALUE_OUTLIER'), items, etl).map((f) => f.name);
    expect(outliers).toContain('quantity');
    for (const k of items.primary_key ?? []) expect(outliers).not.toContain(k); // backend protects key fields
    expect(fieldsFor(spec('MALFORMED_DATE'), items, etl).every((f) => ['date', 'timestamp'].includes(f.type))).toBe(true);
    const nulls = fieldsFor(spec('NULL_VALUE'), items, etl);
    expect(nulls.length).toBeGreaterThan(0);
    expect(nulls.every((f) => f.required)).toBe(true); // optional fields cannot fail a required check
  });
  it('treats entity-level defects as not needing a field', () => {
    expect(targetsField(spec('DUPLICATE_RECORD'))).toBe(false);
    expect(targetsField(spec('INCONSISTENT_FIELD_COMBINATION'))).toBe(false);
    expect(targetsField(spec('NULL_VALUE'))).toBe(true);
    expect(applicableFields(spec('DUPLICATE_RECORD'), etl)).toContain('orders');
  });
  it('requires a rule for INCONSISTENT_FIELD_COMBINATION and a primary key for DUPLICATE_KEY', () => {
    const ruleEntities = new Set(etl.rules.map((r) => r.entity));
    const noRule = etl.entities.find((e) => !ruleEntities.has(e.name));
    if (noRule) expect(ids('etl', noRule.name)).not.toContain('INCONSISTENT_FIELD_COMBINATION');
    expect(ids('etl', [...ruleEntities][0]!)).toContain('INCONSISTENT_FIELD_COMBINATION');
  });
});

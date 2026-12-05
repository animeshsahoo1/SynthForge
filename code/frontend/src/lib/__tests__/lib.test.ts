import { describe, expect, it } from 'vitest';
import { FEEDBACK_EDGES, STEPS, feedbackFrom } from '../journey';
import { CLASSES, toRecordClass } from '../classes';
import { flatten, parseCsv, parseCsvObjects } from '../api/csv';
import { privacyGate } from '../privacy';
import { ApiError, toApiError } from '../api/errors';

describe('journey', () => {
  it('has the eight mandatory steps in order', () => {
    expect(STEPS.map((s) => s.label)).toEqual(['Start', 'Schema', 'Clean Preview', 'Scenario', 'Defect Preview', 'Generate', 'Results', 'Validate']);
    expect(STEPS.map((s) => s.n)).toEqual([1, 2, 3, 4, 5, 6, 7, 8]);
  });
  it('defines the three feedback edges', () => {
    expect(FEEDBACK_EDGES.map((e) => `${e.from}>${e.to}`)).toEqual(['clean-preview>schema', 'defect-preview>scenario', 'validate>scenario']);
    expect(feedbackFrom('validate')).toHaveLength(1);
  });
});

describe('classes', () => {
  it('gives every class a distinct glyph', () => {
    const glyphs = Object.values(CLASSES).map((c) => c.glyph);
    expect(new Set(glyphs).size).toBe(4);
  });
  it('maps unknown input to bad and aliases boundary', () => {
    expect(toRecordClass('boundary')).toBe('boundary_valid');
    expect(toRecordClass('weird')).toBe('bad');
  });
});

describe('csv helpers', () => {
  it('parses quotes, commas and CRLF', () => {
    expect(parseCsv('a,b\r\n"x,1","he said ""hi"""\r\n')).toEqual([['a', 'b'], ['x,1', 'he said "hi"']]);
  });
  it('keeps empty trailing cells', () => {
    expect(parseCsvObjects('a,b,c\n1,,\n')).toEqual([{ a: '1', b: '', c: '' }]);
  });
  it('flattens nested objects and joins arrays with |', () => {
    expect(flatten({ a: 1, b: { c: 'x' }, t: ['S1', 'S4'], n: null })).toEqual({ a: '1', 'b.c': 'x', t: 'S1|S4', n: '<null>' });
  });
});

describe('privacy gate (requirement 17)', () => {
  it('rejects SQL with INSERT and reports the line', () => {
    const r = privacyGate('CREATE TABLE t (id int);\nINSERT INTO t VALUES (1);', 'sql_ddl');
    expect(r?.rule).toBe('definitions-only');
    expect(r?.location).toBe('line 2');
  });
  it('accepts plain CREATE TABLE', () => {
    expect(privacyGate('CREATE TABLE t (id int PRIMARY KEY);', 'sql_ddl')).toBeNull();
  });
  it('rejects credentials and confidential labels', () => {
    expect(privacyGate('{"api_key": "sk-abcdef123456"}', 'canonical_json')?.code).toBe('credential');
    expect(privacyGate('{"note":"CONFIDENTIAL"}', 'canonical_json')?.code).toBe('sensitive-label');
  });
  it('rejects a JSON array that looks like a dataset and invalid JSON', () => {
    const rows = JSON.stringify(Array.from({ length: 8 }, (_, i) => ({ id: i })));
    expect(privacyGate(rows, 'canonical_json')?.code).toBe('looks-like-data');
    expect(privacyGate('{oops', 'canonical_json')?.code).toBe('invalid-json');
  });
  it('checks JSON Schema like JSON, and OpenAPI like text', () => {
    expect(privacyGate('{oops', 'json_schema')?.code).toBe('invalid-json');
    expect(privacyGate('{"type":"object","properties":{}}', 'json_schema')).toBeNull();
    expect(privacyGate('openapi: 3.0.3\ninfo:\n  title: T\n  description: password = hunter2hunter2\n', 'openapi')?.code).toBe('credential');
    expect(privacyGate('openapi: 3.0.3\ninfo: {title: T, version: "1"}\npaths: {}\n', 'openapi')).toBeNull();
  });
  it('accepts a CSV only as a data dictionary', () => {
    expect(privacyGate('field_name,data_type,required\nid,string,true\n', 'csv_dictionary')).toBeNull();
    const rows = privacyGate('id,name,email\n1,Ann,ann@example.test\n', 'csv_dictionary');
    expect(rows?.code).toBe('not-a-data-dictionary');
    expect(rows?.rule).toBe('definitions-only');
  });
  it('with "detect", picks the checks from the content', () => {
    expect(privacyGate('CREATE TABLE t (id int);\nINSERT INTO t VALUES (1);', 'auto')?.code).toBe('sql-contains-data');
    expect(privacyGate('{oops', 'auto')?.code).toBe('invalid-json');
    expect(privacyGate('id,name\n1,Ann\n', 'auto')?.code).toBe('not-a-data-dictionary');
    expect(privacyGate('field_name,data_type\nid,string\n', 'auto')).toBeNull();
  });
  it('rejects oversized files', () => {
    expect(privacyGate('x'.repeat(1_000_001), 'canonical_json')?.code).toBe('too-large');
  });
});

describe('errors', () => {
  it('wraps unknown errors', () => {
    expect(toApiError(new Error('boom')).kind).toBe('unknown');
    const e = new ApiError('server', 'x');
    expect(toApiError(e)).toBe(e);
  });
});

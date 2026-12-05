import type { ImportFormat, Rejection } from './api/contract';

export const MAX_UPLOAD_BYTES = 1_000_000;

/**
 * Client-side pre-check for requirement 17 (definitions only). It gives instant, explained
 * feedback; the backend privacy gate stays authoritative. Returns a rejection or null.
 */
export function privacyGate(text: string, format: ImportFormat): Rejection | null {
  if (new Blob([text]).size > MAX_UPLOAD_BYTES) {
    return { code: 'too-large', rule: 'upload-size-limit', message: 'File is larger than 1 MB. Schema definitions are small; this looks like a data dump.' };
  }
  const lines = text.split(/\r?\n/);
  const find = (re: RegExp) => {
    const i = lines.findIndex((l) => re.test(l));
    return i >= 0 ? `line ${i + 1}` : undefined;
  };
  if (format === 'sql_ddl') {
    const loc = find(/\b(INSERT\s+INTO|COPY\s+[\w."]+\s+(FROM|TO)|VALUES\s*\()/i);
    if (loc) return { code: 'sql-contains-data', rule: 'definitions-only', location: loc, message: 'SQL contains INSERT/COPY/VALUES statements. Only CREATE TABLE definitions are accepted; records are never uploaded.' };
  }
  const cred = find(/(api[_-]?key|secret|passwd|password|access[_-]?token)["']?\s*[:=]\s*['"]?\S{6,}|-----BEGIN [A-Z ]*PRIVATE KEY-----/i);
  if (cred) return { code: 'credential', rule: 'no-credentials', location: cred, message: 'The file appears to contain a credential or secret. Remove it and try again.' };
  const label = find(/\b(CONFIDENTIAL|PRODUCTION DATA|PROD\s+DUMP|customer data)\b/i);
  if (label) return { code: 'sensitive-label', rule: 'no-confidential-labels', location: label, message: 'The file carries a confidential or production label. SynthForge only accepts fictional definitions.' };
  if (format === 'canonical_json') {
    let parsed: unknown;
    try { parsed = JSON.parse(text); } catch (e) {
      return { code: 'invalid-json', rule: 'parse', message: `Not valid JSON: ${(e as Error).message}` };
    }
    if (Array.isArray(parsed) && parsed.length > 5 && parsed.every((x) => x && typeof x === 'object')) {
      return { code: 'looks-like-data', rule: 'definitions-only', message: `The file is an array of ${parsed.length} similar objects, which looks like a dataset, not a schema definition.` };
    }
  }
  return null;
}

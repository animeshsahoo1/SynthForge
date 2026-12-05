import type { CanonicalSchema } from '@/lib/types';
import type { ModeId, SavedConfig, Scenario } from '@/lib/api';

/** The file a person can give to someone else; it reads back through "Open a configuration file". */
export function configFile(c: { id?: string; name: string; mode: ModeId; version?: number; schema: CanonicalSchema; scenario: Scenario; note?: string; hash?: string }) {
  return { format: 'synthforge-config', format_version: 1, ...c };
}

export const fileName = (name: string) => `${name.trim().replace(/[^A-Za-z0-9._-]+/g, '_') || 'configuration'}.synthforge.json`;

export function downloadJson(name: string, data: unknown) {
  const url = URL.createObjectURL(new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' }));
  const a = Object.assign(document.createElement('a'), { href: url, download: fileName(name) });
  a.click();
  URL.revokeObjectURL(url);
}

export const asFile = (c: SavedConfig) => configFile(c);

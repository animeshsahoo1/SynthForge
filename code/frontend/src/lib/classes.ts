/** Record classes (FAQ Q17). Colour is never the only signal: each class has a glyph and a label. */
export type RecordClass = 'valid' | 'bad' | 'anomaly' | 'boundary_valid';

export interface ClassInfo {
  id: RecordClass;
  label: string;
  glyph: string; // text glyph for plain-text contexts
  shape: 'circle' | 'triangle' | 'diamond' | 'square';
  colorVar: string;
  bgVar: string;
  meaning: string;
}

export const CLASSES: Record<RecordClass, ClassInfo> = {
  valid: { id: 'valid', label: 'Valid', glyph: '●', shape: 'circle', colorVar: 'var(--ok)', bgVar: 'var(--ok-bg)', meaning: 'Passes all checks.' },
  bad: { id: 'bad', label: 'Bad', glyph: '▲', shape: 'triangle', colorVar: 'var(--bad)', bgVar: 'var(--bad-bg)', meaning: 'Deliberately broken; must fail validation.' },
  anomaly: { id: 'anomaly', label: 'Anomaly', glyph: '◆', shape: 'diamond', colorVar: 'var(--warn)', bgVar: 'var(--warn-bg)', meaning: 'Valid but unusual; should be flagged.' },
  boundary_valid: { id: 'boundary_valid', label: 'Boundary', glyph: '■', shape: 'square', colorVar: 'var(--info)', bgVar: 'var(--info-bg)', meaning: 'Exactly at a limit; must pass.' },
};

export function toRecordClass(raw: string): RecordClass {
  if (raw === 'bad' || raw === 'anomaly' || raw === 'boundary_valid' || raw === 'valid') return raw;
  if (raw === 'boundary') return 'boundary_valid';
  return 'bad';
}

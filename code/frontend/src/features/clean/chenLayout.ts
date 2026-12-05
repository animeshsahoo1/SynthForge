import type { CanonicalSchema, Field } from '@/lib/types';

/** Pure layout for a Chen-notation ER diagram: rectangles (entities), diamonds (relationships), ovals (attributes). */
export const ENTITY = { w: 132, h: 48 };
export const DIAMOND = { w: 120, h: 62 };
export const COL = 440;
export const ROW = 380;

export interface EntityNode { name: string; x: number; y: number; fields: number; pk: string[]; rows?: number }
export interface RelNode { id: string; label: string; x: number; y: number; parent: string; child: string; parentCard: string; childCard: string; optionalParent: boolean; cardinality: string }
export interface AttrNode { entity: string; name: string; type: string; x: number; y: number; w: number; h: number; pk: boolean; fk: boolean; fkTo?: string }
export interface Layout { entities: EntityNode[]; rels: RelNode[]; attrs: AttrNode[]; bbox: { x: number; y: number; w: number; h: number } }

const OVAL_H = 34;
export const ovalWidth = (name: string) => Math.max(64, Math.round(name.length * 6.6 + 26));

function cards(c: string): [string, string] {
  switch (c) {
    case 'one_to_one': return ['1', '1'];
    case 'many_to_many': return ['M', 'N'];
    case 'many_to_one': return ['N', '1'];
    default: return ['1', 'N']; // one_to_many
  }
}

/** Foreign-key fields per entity, from relationships' child_key and the parent they point at. */
export function foreignKeys(schema: CanonicalSchema): Map<string, Map<string, string>> {
  const m = new Map<string, Map<string, string>>();
  for (const r of schema.relationships) {
    const e = m.get(r.child) ?? new Map<string, string>();
    for (const k of r.child_key ?? []) e.set(k, r.parent);
    m.set(r.child, e);
  }
  return m;
}

export function computeLayout(schema: CanonicalSchema, expanded: ReadonlySet<string>, counts?: Record<string, number>): Layout {
  const depth = new Map<string, number>(schema.entities.map((e) => [e.name, 0]));
  for (let i = 0; i < schema.entities.length; i++)
    for (const r of schema.relationships) if (r.parent !== r.child) depth.set(r.child, Math.max(depth.get(r.child) ?? 0, (depth.get(r.parent) ?? 0) + 1));
  const rowsIn = new Map<number, number>();
  const entities: EntityNode[] = schema.entities.map((e) => {
    const d = depth.get(e.name) ?? 0;
    const row = rowsIn.get(d) ?? 0;
    rowsIn.set(d, row + 1);
    return { name: e.name, x: d * COL, y: row * ROW, fields: e.fields.length, pk: e.primary_key ?? [], rows: counts?.[e.name] };
  });
  const at = new Map(entities.map((e) => [e.name, e]));

  const rels: RelNode[] = [];
  for (const r of schema.relationships) {
    const p = at.get(r.parent), c = at.get(r.child);
    if (!p || !c) continue;
    const [pc, cc] = cards(r.cardinality);
    const self = p === c;
    rels.push({
      id: r.relationship_id, label: r.relationship_id, parent: r.parent, child: r.child,
      parentCard: r.optional_parent ? `0..${pc}` : pc, childCard: cc, optionalParent: !!r.optional_parent, cardinality: r.cardinality,
      x: self ? p.x + 170 : (p.x + c.x) / 2, y: self ? p.y - 110 : (p.y + c.y) / 2,
    });
  }

  const fks = foreignKeys(schema);
  const attrs: AttrNode[] = [];
  for (const e of schema.entities) {
    if (!expanded.has(e.name)) continue;
    const en = at.get(e.name)!;
    const n = e.fields.length;
    const R = Math.max(130, (n * 84) / (2 * Math.PI));
    e.fields.forEach((f: Field, i) => {
      const a = -Math.PI / 2 + (2 * Math.PI * i) / n;
      attrs.push({
        entity: e.name, name: f.name, type: f.type,
        x: en.x + R * 1.25 * Math.cos(a), y: en.y + R * Math.sin(a), w: ovalWidth(f.name), h: OVAL_H,
        pk: !!e.primary_key?.includes(f.name), fk: !!fks.get(e.name)?.has(f.name), fkTo: fks.get(e.name)?.get(f.name),
      });
    });
  }

  let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
  const grow = (x: number, y: number, w: number, h: number) => { x0 = Math.min(x0, x - w / 2); y0 = Math.min(y0, y - h / 2); x1 = Math.max(x1, x + w / 2); y1 = Math.max(y1, y + h / 2); };
  for (const e of entities) grow(e.x, e.y, ENTITY.w, ENTITY.h);
  for (const r of rels) grow(r.x, r.y, DIAMOND.w, DIAMOND.h);
  for (const a of attrs) grow(a.x, a.y, a.w, a.h);
  if (!Number.isFinite(x0)) { x0 = y0 = 0; x1 = y1 = 1; }
  return { entities, rels, attrs, bbox: { x: x0, y: y0, w: x1 - x0, h: y1 - y0 } };
}

/** Transform that centres the bounding box inside a w x h viewport with a margin. */
export function fitTransform(bbox: Layout['bbox'], w: number, h: number, margin = 32, maxZoom = 1.4) {
  const k = Math.min(maxZoom, Math.max(0.1, Math.min((w - 2 * margin) / bbox.w, (h - 2 * margin) / bbox.h)));
  return { k, x: w / 2 - (bbox.x + bbox.w / 2) * k, y: h / 2 - (bbox.y + bbox.h / 2) * k };
}

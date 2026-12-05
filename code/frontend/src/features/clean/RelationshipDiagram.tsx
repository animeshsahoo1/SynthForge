import { useMemo } from 'react';
import type { CanonicalSchema } from '@/lib/types';

const W = 150, H = 44, GX = 70, GY = 36;

/** Dependency-free SVG diagram of entities and relationships. A table with the same data is rendered next to it. */
export function RelationshipDiagram({ schema, counts }: { schema: CanonicalSchema; counts?: Record<string, number> }) {
  const layout = useMemo(() => {
    const depth = new Map<string, number>(schema.entities.map((e) => [e.name, 0]));
    for (let i = 0; i < schema.entities.length; i++)
      for (const r of schema.relationships) depth.set(r.child, Math.max(depth.get(r.child) ?? 0, (depth.get(r.parent) ?? 0) + 1));
    const cols = new Map<number, string[]>();
    for (const e of schema.entities) cols.set(depth.get(e.name)!, [...(cols.get(depth.get(e.name)!) ?? []), e.name]);
    const pos = new Map<string, { x: number; y: number }>();
    for (const [d, names] of cols) names.forEach((n, i) => pos.set(n, { x: 12 + d * (W + GX), y: 12 + i * (H + GY) }));
    const maxCol = Math.max(0, ...cols.keys());
    const maxRows = Math.max(1, ...Array.from(cols.values()).map((c) => c.length));
    return { pos, width: 24 + (maxCol + 1) * W + maxCol * GX, height: 24 + maxRows * H + (maxRows - 1) * GY };
  }, [schema]);
  const label = `Entity relationship diagram: ${schema.relationships.map((r) => `${r.parent} to ${r.child} (${r.cardinality.replace(/_/g, ' ')}${r.optional_parent ? ', optional parent' : ''})`).join('; ') || 'no relationships'}`;
  return (
    <div className="overflow-x-auto">
      <svg role="img" aria-label={label} width={layout.width} height={layout.height} viewBox={`0 0 ${layout.width} ${layout.height}`} className="max-w-none">
        <defs><marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0 0 10 5 0 10z" fill="var(--ink-muted)" /></marker></defs>
        {schema.relationships.map((r) => {
          const a = layout.pos.get(r.parent), b = layout.pos.get(r.child);
          if (!a || !b) return null;
          const same = a.x === b.x;
          const x1 = same ? a.x + W / 2 : a.x + W, y1 = same ? a.y + H : a.y + H / 2;
          const x2 = same ? b.x + W / 2 : b.x, y2 = same ? b.y : b.y + H / 2;
          return (
            <g key={r.relationship_id}>
              <path d={`M${x1} ${y1} C${x1 + 30} ${y1}, ${x2 - 30} ${y2}, ${x2} ${y2}`} fill="none" stroke="var(--ink-muted)" strokeWidth="1.5" strokeDasharray={r.optional_parent ? '5 4' : undefined} markerEnd="url(#arrow)" />
              <text x={(x1 + x2) / 2} y={(y1 + y2) / 2 - 5} textAnchor="middle" fontSize="10" fill="var(--ink-muted)" stroke="var(--surface)" strokeWidth="3" paintOrder="stroke">{r.cardinality === 'one_to_one' ? '1:1' : r.cardinality === 'one_to_many' ? '1:N' : r.cardinality}</text>
            </g>
          );
        })}
        {schema.entities.map((e) => {
          const p = layout.pos.get(e.name)!;
          return (
            <g key={e.name} transform={`translate(${p.x} ${p.y})`}>
              <rect width={W} height={H} rx="6" fill="var(--surface)" stroke="var(--line)" strokeWidth="1.5" />
              <text x="10" y="19" fontSize="12" fontWeight="600" fill="var(--ink)">{e.name.length > 20 ? `${e.name.slice(0, 19)}…` : e.name}</text>
              <text x="10" y="34" fontSize="10" fill="var(--ink-muted)">{counts?.[e.name] !== undefined ? `${counts[e.name]} rows · ` : ''}{e.fields.length} fields{e.primary_key?.length ? ` · PK ${e.primary_key.join('+')}` : ''}</text>
            </g>
          );
        })}
      </svg>
    </div>
  );
}

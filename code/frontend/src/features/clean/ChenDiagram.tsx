import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { Button } from '@/components/ui';
import type { CanonicalSchema } from '@/lib/types';
import { DIAMOND, ENTITY, computeLayout, fitTransform } from './chenLayout';

interface View { x: number; y: number; k: number }
const MIN_K = 0.15, MAX_K = 3;
const clamp = (k: number) => Math.min(MAX_K, Math.max(MIN_K, k));

/**
 * Interactive Chen-notation ER diagram built from the schema (no layout library):
 * rectangle = entity (click to expand its attributes), diamond = relationship, oval = attribute,
 * underlined = primary key, dashed oval = foreign key, line labels = cardinality. Wheel/buttons zoom, drag pans, Fit resets.
 */
export function ChenDiagram({ schema, counts }: { schema: CanonicalSchema; counts?: Record<string, number> }) {
  const [expanded, setExpanded] = useState<Set<string>>(() => new Set());
  const [view, setView] = useState<View>({ x: 0, y: 0, k: 1 });
  const box = useRef<HTMLDivElement>(null);
  const drag = useRef<{ x: number; y: number; vx: number; vy: number; moved: boolean } | null>(null);
  const fitted = useRef(false);
  const layout = useMemo(() => computeLayout(schema, expanded, counts), [schema, expanded, counts]);

  const size = () => ({ w: box.current?.clientWidth || 800, h: box.current?.clientHeight || 460 });
  const fit = useCallback(() => { const { w, h } = size(); setView(fitTransform(layout.bbox, w, h)); }, [layout.bbox]);
  // Fit once for the initial collapsed layout and whenever the schema changes; expansion keeps the user's view.
  useEffect(() => { fitted.current = false; }, [schema]);
  useEffect(() => { if (!fitted.current) { fitted.current = true; fit(); } }, [fit, schema]);

  const zoomAt = useCallback((factor: number, cx: number, cy: number) => setView((v) => {
    const k = clamp(v.k * factor);
    return { k, x: cx - ((cx - v.x) / v.k) * k, y: cy - ((cy - v.y) / v.k) * k };
  }), []);
  const zoomCentre = (f: number) => { const { w, h } = size(); zoomAt(f, w / 2, h / 2); };

  useEffect(() => { // non-passive wheel so the page does not scroll while zooming
    const el = box.current; if (!el) return;
    const onWheel = (e: WheelEvent) => { e.preventDefault(); const r = el.getBoundingClientRect(); zoomAt(e.deltaY < 0 ? 1.12 : 1 / 1.12, e.clientX - r.left, e.clientY - r.top); };
    el.addEventListener('wheel', onWheel, { passive: false });
    return () => el.removeEventListener('wheel', onWheel);
  }, [zoomAt]);

  const toggle = (name: string) => setExpanded((s) => { const n = new Set(s); if (n.has(name)) n.delete(name); else n.add(name); return n; });
  const allOpen = expanded.size === schema.entities.length;
  const pos = new Map(layout.entities.map((e) => [e.name, e]));
  const label = `Entity relationship diagram in Chen notation: ${schema.entities.length} entities. ${schema.relationships.map((r) => `${r.parent} to ${r.child}, ${r.cardinality.replace(/_/g, ' ')}${r.optional_parent ? ', optional parent' : ''}`).join('; ') || 'No relationships.'}`;

  return (
    <div>
      <div className="mb-2 flex flex-wrap items-center gap-1.5" role="toolbar" aria-label="Diagram controls">
        <Button size="sm" onClick={() => zoomCentre(1.25)} aria-label="Zoom in">+</Button>
        <Button size="sm" onClick={() => zoomCentre(1 / 1.25)} aria-label="Zoom out">−</Button>
        <Button size="sm" onClick={fit}>Fit to view</Button>
        <Button size="sm" onClick={() => setExpanded(allOpen ? new Set() : new Set(schema.entities.map((e) => e.name)))}>{allOpen ? 'Collapse all' : 'Expand all'}</Button>
        <span className="ml-auto text-xs text-muted" aria-live="polite">{Math.round(view.k * 100)}% · drag to pan · scroll to zoom · click an entity to show its attributes</span>
      </div>
      <div
        ref={box} data-testid="chen-viewport"
        className="relative h-[28rem] touch-none overflow-hidden rounded-md border border-line bg-surface-2/40"
        onPointerDown={(e) => { if ((e.target as Element).closest('[data-entity]')) { drag.current = { x: e.clientX, y: e.clientY, vx: view.x, vy: view.y, moved: false }; return; } (e.currentTarget as HTMLElement).setPointerCapture?.(e.pointerId); drag.current = { x: e.clientX, y: e.clientY, vx: view.x, vy: view.y, moved: false }; }}
        onPointerMove={(e) => { const d = drag.current; if (!d || !(e.buttons & 1)) return; const dx = e.clientX - d.x, dy = e.clientY - d.y; if (Math.abs(dx) + Math.abs(dy) > 4) d.moved = true; if (d.moved) setView((v) => ({ ...v, x: d.vx + dx, y: d.vy + dy })); }}
        onPointerUp={() => { setTimeout(() => { drag.current = null; }); }}
        onKeyDown={(e) => {
          const step = 40;
          if (e.key === '+' || e.key === '=') zoomCentre(1.25); else if (e.key === '-') zoomCentre(1 / 1.25); else if (e.key === '0') fit();
          else if (e.key === 'ArrowLeft') setView((v) => ({ ...v, x: v.x + step })); else if (e.key === 'ArrowRight') setView((v) => ({ ...v, x: v.x - step }));
          else if (e.key === 'ArrowUp') setView((v) => ({ ...v, y: v.y + step })); else if (e.key === 'ArrowDown') setView((v) => ({ ...v, y: v.y - step }));
          else return;
          e.preventDefault();
        }}
      >
        <svg role="group" aria-label={label} width="100%" height="100%" tabIndex={0} className="block cursor-grab active:cursor-grabbing focus-visible:outline-2">
          <g transform={`translate(${view.x} ${view.y}) scale(${view.k})`} data-testid="chen-canvas">
            {layout.rels.map((r) => {
              const p = pos.get(r.parent)!, c = pos.get(r.child)!;
              const dash = r.optionalParent ? '6 4' : undefined;
              const mid = (a: number, b: number, t: number) => a + (b - a) * t;
              return (
                <g key={r.id}>
                  <line x1={p.x} y1={p.y} x2={r.x} y2={r.y} stroke="var(--ink-muted)" strokeWidth="1.6" strokeDasharray={dash} />
                  <line x1={r.x} y1={r.y} x2={c.x} y2={c.y} stroke="var(--ink-muted)" strokeWidth="1.6" />
                  <text x={mid(p.x, r.x, 0.38)} y={mid(p.y, r.y, 0.38) - 7} textAnchor="middle" fontSize="13" fontWeight="700" fill="var(--ink)" stroke="var(--surface)" strokeWidth="4" paintOrder="stroke" data-card={`${r.id}:parent`}>{r.parentCard}</text>
                  <text x={mid(r.x, c.x, 0.62)} y={mid(r.y, c.y, 0.62) - 7} textAnchor="middle" fontSize="13" fontWeight="700" fill="var(--ink)" stroke="var(--surface)" strokeWidth="4" paintOrder="stroke" data-card={`${r.id}:child`}>{r.childCard}</text>
                  <g data-relationship={r.id}>
                    <title>{`${r.id}: ${r.parent} ${r.parentCard} to ${r.childCard} ${r.child} (${r.cardinality.replace(/_/g, ' ')}${r.optionalParent ? ', parent optional' : ''})`}</title>
                    <polygon points={`${r.x},${r.y - DIAMOND.h / 2} ${r.x + DIAMOND.w / 2},${r.y} ${r.x},${r.y + DIAMOND.h / 2} ${r.x - DIAMOND.w / 2},${r.y}`} fill="var(--surface)" stroke="var(--info)" strokeWidth="2" />
                    <text x={r.x} y={r.y + 4} textAnchor="middle" fontSize="11" fill="var(--ink)">{r.label.length > 12 ? `${r.label.slice(0, 11)}…` : r.label}</text>
                  </g>
                </g>
              );
            })}
            {layout.attrs.map((a) => {
              const en = pos.get(a.entity)!;
              return (
                <g key={`${a.entity}.${a.name}`} data-attr={`${a.entity}.${a.name}`} data-pk={a.pk || undefined} data-fk={a.fk || undefined}>
                  <title>{`${a.entity}.${a.name}: ${a.type}${a.pk ? ', primary key' : ''}${a.fk ? `, foreign key to ${a.fkTo}` : ''}`}</title>
                  <line x1={en.x} y1={en.y} x2={a.x} y2={a.y} stroke="var(--line)" strokeWidth="1.3" />
                  <ellipse cx={a.x} cy={a.y} rx={a.w / 2} ry={a.h / 2} fill="var(--surface)" stroke={a.pk ? 'var(--brand)' : a.fk ? 'var(--info)' : 'var(--ink-muted)'} strokeWidth={a.pk ? 2.2 : 1.5} strokeDasharray={a.fk ? '4 3' : undefined} />
                  <text x={a.x} y={a.y + 4} textAnchor="middle" fontSize="12" fill="var(--ink)" textDecoration={a.pk ? 'underline' : undefined} style={a.pk ? { textDecoration: 'underline', fontWeight: 700 } : undefined}>{a.name}</text>
                  {a.fk && <text x={a.x} y={a.y + a.h / 2 + 11} textAnchor="middle" fontSize="9.5" fill="var(--info)">FK → {a.fkTo}</text>}
                </g>
              );
            })}
            {layout.entities.map((e) => {
              const open = expanded.has(e.name);
              return (
                <g
                  key={e.name} data-entity={e.name} role="button" tabIndex={0} aria-expanded={open}
                  aria-label={`${e.name}: ${e.fields} attributes${e.pk.length ? `, key ${e.pk.join(', ')}` : ''}. ${open ? 'Collapse' : 'Expand'} attributes`}
                  className="cursor-pointer"
                  onClick={() => { if (!drag.current?.moved) toggle(e.name); }}
                  onKeyDown={(ev) => { if (ev.key === 'Enter' || ev.key === ' ') { ev.preventDefault(); ev.stopPropagation(); toggle(e.name); } }}
                >
                  <rect x={e.x - ENTITY.w / 2} y={e.y - ENTITY.h / 2} width={ENTITY.w} height={ENTITY.h} rx="3" fill={open ? 'var(--surface-2)' : 'var(--surface)'} stroke="var(--ink)" strokeWidth="2.2" />
                  <text x={e.x} y={e.y - 2} textAnchor="middle" fontSize="14" fontWeight="700" fill="var(--ink)">{e.name.length > 15 ? `${e.name.slice(0, 14)}…` : e.name}</text>
                  <text x={e.x} y={e.y + 14} textAnchor="middle" fontSize="10" fill="var(--ink-muted)">{open ? '▾' : '▸'} {e.fields} attributes{e.rows !== undefined ? ` · ${e.rows} rows` : ''}</text>
                </g>
              );
            })}
          </g>
        </svg>
      </div>
      <ul className="mt-2 flex flex-wrap gap-x-5 gap-y-1 text-xs text-muted" aria-label="Legend">
        <li>▭ Entity</li><li>◇ Relationship</li><li>◯ Attribute</li><li><span className="font-bold text-ink underline">Underlined</span> primary key</li><li>- - dashed oval: foreign key</li><li>1, N, M: cardinality · 0..1: optional parent</li>
      </ul>
    </div>
  );
}

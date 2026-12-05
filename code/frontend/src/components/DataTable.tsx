import { useEffect, useMemo, useState } from 'react';
import type { CellFlag, PreviewRow, PreviewTable } from '@/lib/api';
import { CLASSES, type RecordClass } from '@/lib/classes';
import { Button, Tooltip, cx } from './ui';
import { ClassGlyph } from './icons';

const PAGE = 25;
const ABSENT = <span className="italic text-muted">&lt;absent&gt;</span>;

function FlaggedCell({ value, flag }: { value: string | undefined; flag: CellFlag }) {
  const info = CLASSES[flag.class];
  const shown = value === undefined ? ABSENT : value === '' ? <span className="italic text-muted">&lt;empty&gt;</span> : value;
  return (
    <Tooltip text={`${info.label}: ${flag.explanation}`}>
      <span
        tabIndex={0}
        data-flag={flag.class}
        aria-label={`${info.label} value ${value === undefined ? 'absent' : value || 'empty'}. ${flag.explanation}`}
        className="inline-flex max-w-[22rem] cursor-help items-center gap-1.5 rounded border px-1.5 py-0.5"
        style={{ background: info.bgVar, color: info.colorVar, borderColor: info.colorVar }}
      >
        <ClassGlyph cls={flag.class} size={11} />
        <span className="truncate font-medium">{shown}</span>
      </span>
    </Tooltip>
  );
}

export interface DataTableProps {
  table: PreviewTable;
  /** 'all' shows every row; 'flagged' only rows carrying a flag */
  filter?: 'all' | 'flagged';
  caption?: string;
}

const flaggedRow = (r: PreviewRow) => r.rowFlags.length > 0 || Object.keys(r.flags).length > 0;

/** Paginated, accessible table. Flagged cells use class colour + glyph + tooltip text (never colour alone). */
export function DataTable({ table, filter = 'all', caption }: DataTableProps) {
  const rows = useMemo(() => (filter === 'flagged' ? table.rows.filter(flaggedRow) : table.rows), [table.rows, filter]);
  const [page, setPage] = useState(0);
  useEffect(() => setPage(0), [table.entity, filter, table.rows.length]);
  const pages = Math.max(1, Math.ceil(rows.length / PAGE));
  const slice = rows.slice(page * PAGE, page * PAGE + PAGE);
  const from = rows.length ? page * PAGE + 1 : 0;
  return (
    <div>
      <div className="max-h-[32rem] overflow-auto rounded-md border border-line">
        <table className="w-full min-w-max border-collapse text-left text-[13px]">
          <caption className="sr-only">{caption ?? `${table.entity} records`}</caption>
          <thead className="sticky top-0 z-10 bg-surface-2 text-xs uppercase text-muted">
            <tr>
              <th scope="col" className="px-2 py-2">#</th>
              {table.columns.map((c) => <th scope="col" key={c} className="whitespace-nowrap px-2 py-2 font-medium">{c}</th>)}
            </tr>
          </thead>
          <tbody>
            {slice.map((r) => (
              <tr key={`${r.position}-${r.key}`} className={cx('border-t border-line/60', r.rowFlags.length > 0 && 'bg-bad-bg/40')}>
                <th scope="row" className="whitespace-nowrap px-2 py-1.5 font-mono text-xs font-normal text-muted">
                  <span className="inline-flex items-center gap-1.5">
                    {r.position}
                    {r.rowFlags.map((f) => (
                      <Tooltip key={f.ledgerId} text={`${CLASSES[f.class].label}: ${f.explanation}`}>
                        <span tabIndex={0} aria-label={`${CLASSES[f.class].label} row. ${f.explanation}`} className="inline-flex cursor-help items-center gap-1 rounded px-1 text-[11px]" style={{ color: CLASSES[f.class].colorVar, background: CLASSES[f.class].bgVar }}>
                          <ClassGlyph cls={f.class} size={10} />{f.defectName}
                        </span>
                      </Tooltip>
                    ))}
                  </span>
                </th>
                {table.columns.map((c) => {
                  const v = r.cells[c];
                  const flag = r.flags[c];
                  return <td key={c} className="max-w-[22rem] px-2 py-1.5 align-top">{flag ? <FlaggedCell value={v} flag={flag} /> : v === undefined ? ABSENT : <span className="block truncate" title={v}>{v}</span>}</td>;
                })}
              </tr>
            ))}
            {slice.length === 0 && <tr><td colSpan={table.columns.length + 1} className="px-3 py-6 text-center text-muted">No rows to show.</td></tr>}
          </tbody>
        </table>
      </div>
      <div className="mt-2 flex flex-wrap items-center justify-between gap-2 text-xs text-muted" aria-live="polite">
        <span>Rows {from}–{Math.min(rows.length, (page + 1) * PAGE)} of {rows.length}{filter === 'flagged' ? ` flagged (${table.totalRows} in ${table.entity})` : ''}</span>
        <span className="flex items-center gap-1">
          <Button size="sm" disabled={page === 0} onClick={() => setPage((p) => p - 1)} aria-label="Previous page">Prev</Button>
          <span>Page {page + 1} / {pages}</span>
          <Button size="sm" disabled={page + 1 >= pages} onClick={() => setPage((p) => p + 1)} aria-label="Next page">Next</Button>
        </span>
      </div>
    </div>
  );
}

export function ClassLegend({ classes = ['valid', 'bad', 'anomaly', 'boundary_valid'] }: { classes?: RecordClass[] }) {
  return (
    <ul className="flex flex-wrap gap-x-4 gap-y-1 text-xs" aria-label="Legend">
      {classes.map((c) => <li key={c} className="flex items-center gap-1.5"><ClassGlyph cls={c} size={11} /><span className="font-medium">{CLASSES[c].label}</span><span className="text-muted">{CLASSES[c].meaning}</span></li>)}
    </ul>
  );
}

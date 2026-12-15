import { useState } from 'react';
import { useMutation } from '@tanstack/react-query';
import { PanelCard } from '@/app/StepFrame';
import { Badge, Button, Input, Select, cx, useToast } from '@/components/ui';
import { ErrorState } from '@/components/feedback';
import { Segmented } from './shared';
import { IconAlert, IconCheck, IconDatabase, IconFile, IconLock } from '@/components/icons';
import { api, toApiError, type DbLoadResult, type DbTarget } from '@/lib/api';
import { useDraft } from '@/state/draft';

type Kind = 'postgres' | 'sqlite';
type How = 'fields' | 'url';

/** Step 9 for table data (Relational ETL, Web form): load the tables into a database the user connects to. */
export function DatabaseDelivery() {
  const { draft, dispatch } = useDraft();
  const run = draft.run!;
  const [kind, setKind] = useState<Kind>('postgres');
  const [how, setHow] = useState<How>('fields');
  const [pg, setPg] = useState({ host: 'localhost', port: '5432', database: '', user: '', password: '', sslmode: 'prefer' });
  const [url, setUrl] = useState('');
  const [path, setPath] = useState('');
  const set = (patch: Partial<typeof pg>) => { setPg((p) => ({ ...p, ...patch })); test.reset(); };

  const target = (): DbTarget => kind === 'sqlite' ? { kind, path: path.trim() }
    : how === 'url' ? { kind, url: url.trim() }
    : { kind, host: pg.host.trim(), port: Number(pg.port) || 5432, database: pg.database.trim(), user: pg.user.trim(), password: pg.password, sslmode: pg.sslmode };
  const test = useMutation({ mutationFn: () => api.testDatabase(target()) });
  const load = useMutation({
    mutationFn: () => api.loadRun(run, target()),
    onSuccess: (r) => dispatch({ type: 'setLoaded', loaded: { runId: r.runId, where: r.schema ?? r.database } }),
  });

  const ready = kind === 'sqlite' ? !!path.trim() : how === 'url' ? !!url.trim() : !!(pg.host.trim() && pg.database.trim() && pg.user.trim());
  const entities = draft.schema?.entities.map((e) => e.name) ?? [];
  const volume = draft.scenario?.volume ?? {};
  const totalRows = entities.reduce((n, e) => n + (Number.isFinite(volume[e]) ? volume[e]! : 0), 0);
  const schemaName = `synthforge_${run.runId.toLowerCase().replace(/[^a-z0-9_]/g, '_')}`;

  return (
    <>
      <p className="max-w-3xl text-[15px] text-muted">Put the generated tables into a database you connect to. Every load goes somewhere new, so nothing you already have is changed: a new schema in PostgreSQL, or a new file for SQLite.</p>

      <div className="grid grid-cols-[minmax(0,1fr)] gap-4 lg:grid-cols-[minmax(0,1fr)_19rem]">
        <div className="min-w-0 space-y-4">
          <PanelCard title="Database">
            <Segmented label="Database type" value={kind} onChange={(k) => { setKind(k); test.reset(); load.reset(); }}
              options={[{ id: 'postgres', label: 'PostgreSQL', icon: <IconDatabase size={14} /> }, { id: 'sqlite', label: 'SQLite file', icon: <IconFile size={14} /> }]} />

            {kind === 'postgres' && (
              <div className="mt-4 space-y-4">
                <Segmented small label="How to connect" value={how} onChange={(h) => { setHow(h); test.reset(); }}
                  options={[{ id: 'fields', label: 'Connection fields' }, { id: 'url', label: 'Connection URL' }]} />
                {how === 'fields' ? (
                  <div className="grid gap-3 sm:grid-cols-[minmax(0,2fr)_minmax(0,1fr)]">
                    <Input label="Host" value={pg.host} autoComplete="off" onChange={(e) => set({ host: e.target.value })} />
                    <Input label="Port" type="number" min={1} max={65535} value={pg.port} onChange={(e) => set({ port: e.target.value })} />
                    <Input label="Database" value={pg.database} autoComplete="off" placeholder="for example analytics" onChange={(e) => set({ database: e.target.value })} />
                    <Select label="SSL" value={pg.sslmode} onChange={(e) => set({ sslmode: e.target.value })}>
                      <option value="prefer">prefer</option><option value="require">require</option><option value="verify-full">verify-full</option><option value="disable">disable</option>
                    </Select>
                    <Input label="User" value={pg.user} autoComplete="off" onChange={(e) => set({ user: e.target.value })} />
                    <Input label="Password" type="password" value={pg.password} autoComplete="new-password" onChange={(e) => set({ password: e.target.value })} />
                  </div>
                ) : (
                  <Input label="Connection URL" type="password" value={url} autoComplete="off" placeholder="postgresql://user:password@host:5432/database"
                    hint="Paste the full URL; it may include the password." onChange={(e) => { setUrl(e.target.value); test.reset(); }} />
                )}
              </div>
            )}

            {kind === 'sqlite' && (
              <Input className="mt-4" label="New database file" value={path} autoComplete="off" placeholder="C:\data\synthforge.db"
                hint="Created on the machine running the SynthForge server. Must end in .db, .sqlite or .sqlite3; an existing file is never overwritten."
                onChange={(e) => { setPath(e.target.value); test.reset(); }} />
            )}

            <div className="mt-5 flex flex-wrap items-center gap-2 border-t border-line pt-4">
              <Button disabled={!ready} loading={test.isPending} onClick={() => test.mutate()}>{kind === 'sqlite' ? 'Check path' : 'Test connection'}</Button>
              <Button variant="primary" disabled={!ready} loading={load.isPending} onClick={() => load.mutate()}>
                <IconDatabase /> {kind === 'sqlite' ? 'Create SQLite file' : 'Load into PostgreSQL'}
              </Button>
              <span className="flex-1" />
              {test.isSuccess && (
                <span className={cx('inline-flex items-center gap-1.5 text-[13px]', test.data.message ? 'text-warn' : 'text-ok')}>
                  {test.data.message ? <IconAlert size={14} /> : <IconCheck size={14} />}
                  {test.data.message ?? <>Connected · {test.data.server}{test.data.user ? ` · ${test.data.user}@${test.data.database}` : ''}</>}
                </span>
              )}
            </div>
            {test.isError && <p role="alert" className="mt-3 rounded-lg bg-bad-bg px-3 py-2 text-[13px] text-bad">{toApiError(test.error).message}</p>}
            {kind === 'postgres' && (
              <p className="mt-3 flex items-start gap-2 text-xs text-muted"><IconLock size={13} className="mt-px flex-none" />The password is used for this request only. It is not saved in the browser, in a configuration or on the server.</p>
            )}
          </PanelCard>

          {load.isError && <ErrorState error={load.error} onRetry={() => load.mutate()} />}
          {load.isSuccess && <LoadedPanel result={load.data} />}
        </div>

        <aside className="space-y-4 lg:sticky lg:top-4 lg:self-start" aria-label="What will be loaded">
          <PanelCard title="What will be loaded">
            <dl className="space-y-1.5 text-[13px]">
              <div className="flex justify-between gap-3"><dt className="text-muted">Run</dt><dd className="truncate font-mono text-[12px]">{run.runId}</dd></div>
              <div className="flex justify-between gap-3"><dt className="text-muted">Tables</dt><dd className="font-mono">{entities.length}</dd></div>
              <div className="flex justify-between gap-3"><dt className="text-muted">Rows (about)</dt><dd className="font-mono">{totalRows.toLocaleString()}</dd></div>
            </dl>
            <ul className="mt-3 space-y-1 border-t border-line pt-3 text-[12.5px]">
              {entities.map((e) => <li key={e} className="flex justify-between gap-3"><span className="truncate font-mono">{e}</span><span className="text-faint">{Number.isFinite(volume[e]) ? volume[e]!.toLocaleString() : 'derived'}</span></li>)}
            </ul>
            <p className="mt-3 border-t border-line pt-3 text-xs leading-snug text-muted">
              {kind === 'postgres' ? <>Goes into a new schema <span className="break-all font-mono text-ink">{schemaName}</span> (with _2, _3 … if you load again).</> : <>Goes into the new file you name.</>}
              {' '}Planted rows the database refuses are kept in <span className="font-mono">_synthforge_rejected_rows</span>.
            </p>
          </PanelCard>
        </aside>
      </div>
    </>
  );
}

function LoadedPanel({ result: r }: { result: DbLoadResult }) {
  const toast = useToast();
  const loaded = r.tables.reduce((n, t) => n + t.loaded, 0);
  const where = r.kind === 'postgres' ? <>schema <span className="font-mono">{r.schema}</span> in <span className="font-mono">{r.database}</span></> : <span className="break-all font-mono">{r.database}</span>;
  return (
    <PanelCard title="Loaded" aside={<Badge tone="ok"><IconCheck size={12} /> {(r.elapsedMs / 1000).toFixed(1)} s</Badge>}>
      <p className="text-[14px]">{loaded.toLocaleString()} rows in {r.tables.length} tables, into {where}.</p>
      <div className="mt-3 overflow-x-auto">
        <table className="w-full min-w-[30rem] text-left text-sm">
          <caption className="sr-only">Rows loaded per table</caption>
          <thead className="text-xs text-muted"><tr className="border-b border-line"><th className="py-1.5 pr-3 font-medium">Table</th><th className="pr-3 text-right font-medium">Rows</th><th className="pr-3 text-right font-medium">Loaded</th><th className="pr-3 text-right font-medium">Refused</th><th className="font-medium">Why refused</th></tr></thead>
          <tbody>{r.tables.map((t) => (
            <tr key={t.entity} className="border-b border-line/60 last:border-0">
              <td className="py-1.5 pr-3 font-mono text-[12.5px]">{t.entity}</td>
              <td className="pr-3 text-right tabular-nums">{t.rows}</td>
              <td className="pr-3 text-right tabular-nums">{t.loaded}</td>
              <td className={cx('pr-3 text-right tabular-nums', t.refused > 0 && 'font-medium text-warn')}>{t.refused}</td>
              <td className="max-w-[20rem] truncate text-xs text-muted" title={t.reasons.join('\n')}>{t.reasons[0] ?? '—'}</td>
            </tr>))}</tbody>
        </table>
      </div>
      <div className="mt-3 space-y-1.5 text-xs text-muted">
        {r.refused > 0 && <p><strong className="font-medium text-ink">{r.refused} refused rows</strong> are planted defects the database itself enforces (keys, required values, lengths, types). Each is kept, with the reason, in <span className="font-mono">_synthforge_rejected_rows</span>.</p>}
        {r.kind === 'postgres' && <p>Foreign keys are added NOT VALID, so orphan rows stay in the tables for your checks to find.</p>}
        {r.notes.map((n) => <p key={n}>Note: {n}</p>)}
      </div>
      {r.query && (
        <div className="mt-3 flex items-center gap-2 rounded-lg bg-surface-2 px-3 py-2">
          <code className="min-w-0 flex-1 truncate font-mono text-[12.5px]">{r.query}</code>
          <Button size="sm" variant="ghost" onClick={() => { void navigator.clipboard?.writeText(r.query!); toast.push({ tone: 'success', text: 'Copied.' }); }}>Copy</Button>
        </div>
      )}
    </PanelCard>
  );
}

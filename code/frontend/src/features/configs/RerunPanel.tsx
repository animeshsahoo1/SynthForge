import { useState } from 'react';
import { useMutation } from '@tanstack/react-query';
import { PanelCard } from '@/app/StepFrame';
import { Badge, Button, Input } from '@/components/ui';
import { ErrorState } from '@/components/feedback';
import { api, type RunComparison } from '@/lib/api';
import { useDraft } from '@/state/draft';

const sleep = (ms: number) => new Promise((r) => setTimeout(r, ms));

/** Validate step: run the same configuration again and compare the SHA-256 of every file (the reproducibility demonstration). */
export function RerunPanel() {
  const { draft } = useDraft();
  const run = draft.run!;
  const [seed, setSeed] = useState('');
  const demo = api.source === 'fixture';
  const go = useMutation({
    mutationFn: async (vary: boolean): Promise<RunComparison & { varied: boolean }> => {
      const again = await api.rerun(run, vary ? seed.trim() : undefined);
      for (let i = 0; i < 240; i++) {
        const st = await api.getRunStatus({ runId: again.runId, startedAt: again.startedAt });
        if (st.state === 'succeeded') break;
        if (st.state !== 'running') throw new Error(st.message ?? `The rerun ${st.state}.`);
        await sleep(500);
      }
      return { ...(await api.compareRuns(run.runId, again.runId)), varied: again.varied };
    },
  });
  const r = go.data;
  return (
    <PanelCard title="Reproducibility: run it again">
      <p className="text-sm text-muted">Run the same configuration a second time and compare every file by its SHA-256. The same seed must give byte-identical files; another seed gives a different dataset on purpose.</p>
      {demo && <p className="mt-2 text-[13px] text-muted">Demo mode only replays the organisers' sample packs, so a rerun needs the backend.</p>}
      <div className="mt-3 flex flex-wrap items-end gap-2">
        <Button variant="primary" disabled={demo} loading={go.isPending && go.variables === false} onClick={() => go.mutate(false)}>Rerun with the same seed</Button>
        <Input label="Another seed" value={seed} className="w-44" placeholder="for example 42" onChange={(e) => setSeed(e.target.value)} disabled={demo} />
        <Button disabled={demo || !seed.trim()} loading={go.isPending && go.variables === true} onClick={() => go.mutate(true)}>Rerun with this seed</Button>
      </div>
      {go.isError && <div className="mt-3"><ErrorState error={go.error} onRetry={() => go.reset()} /></div>}
      {r && (
        <div className="mt-3" role="status">
          <p className="flex flex-wrap items-center gap-2 font-medium">
            {r.varied
              ? <><Badge tone={r.identical ? 'warn' : 'info'}>Seed {r.seedA} against {r.seedB}</Badge>{r.identical ? 'The files are identical even with another seed (check the seed was used).' : `${r.different} of ${r.files.length} files differ, as intended.`}</>
              : <><Badge tone={r.identical ? 'ok' : 'bad'}>{r.identical ? 'Identical' : 'Different'}</Badge>{r.identical ? `All ${r.same} files have the same SHA-256 as the first run.` : `${r.different} of ${r.files.length} files differ from the first run.`}</>}
          </p>
          <details className="mt-2"><summary className="cursor-pointer text-sm">Show the files and their hashes</summary>
            <table className="mt-2 w-full text-xs"><caption className="sr-only">SHA-256 of each file in the two runs</caption>
              <thead className="text-left uppercase text-muted"><tr><th>File</th><th>First run</th><th>Second run</th><th>Same</th></tr></thead>
              <tbody>{r.files.map((f) => (
                <tr key={f.path} className="border-t border-line/60"><td className="py-1 font-mono">{f.path}</td><td className="font-mono">{f.a?.slice(0, 12) ?? '—'}</td><td className="font-mono">{f.b?.slice(0, 12) ?? '—'}</td><td>{f.same ? 'yes' : 'no'}</td></tr>
              ))}</tbody>
            </table>
          </details>
        </div>
      )}
    </PanelCard>
  );
}

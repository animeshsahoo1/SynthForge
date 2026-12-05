import { useRef, useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useNavigate } from 'react-router-dom';
import { Badge, Button, Card, Dialog, Skeleton, useToast } from '@/components/ui';
import { ErrorState } from '@/components/feedback';
import { IconDownload, IconTrash, IconUpload } from '@/components/icons';
import { api, toApiError, type ConfigSummary, type Rejection } from '@/lib/api';
import { useDraft } from '@/state/draft';
import { RejectionCard } from '@/features/schema/ImportPanel';
import { configFile, downloadJson } from './files';

const when = (iso: string) => iso.replace('T', ' ').replace('Z', ' UTC');

/** Start page: reopen, clone, download or delete saved configurations, and open one that someone shared as a file. */
export function ConfigsPanel() {
  const { draft, dispatch } = useDraft();
  const nav = useNavigate();
  const toast = useToast();
  const qc = useQueryClient();
  const list = useQuery({ queryKey: ['configs'], queryFn: () => api.listConfigs() });
  const [opening, setOpening] = useState<ConfigSummary | null>(null);
  const [removing, setRemoving] = useState<ConfigSummary | null>(null);
  const [rejection, setRejection] = useState<Rejection | null>(null);
  const picker = useRef<HTMLInputElement>(null);
  const refresh = () => qc.invalidateQueries({ queryKey: ['configs'] });
  const fail = (e: unknown) => toast.push({ tone: 'error', text: toApiError(e).message });

  const open = useMutation({
    mutationFn: (c: ConfigSummary) => api.getConfig(c.id),
    onSuccess: (config) => { dispatch({ type: 'loadConfig', config }); setOpening(null); toast.push({ tone: 'success', text: `Opened ${config.name} (version ${config.version}).` }); nav('/scenario'); },
    onError: fail,
  });
  const clone = useMutation({ mutationFn: (c: ConfigSummary) => api.cloneConfig(c.id), onSuccess: (r) => { toast.push({ tone: 'success', text: `Cloned as ${r.name}.` }); refresh(); }, onError: fail });
  const remove = useMutation({ mutationFn: (c: ConfigSummary) => api.deleteConfig(c.id), onSuccess: () => { setRemoving(null); refresh(); }, onError: fail });
  const download = useMutation({ mutationFn: (c: ConfigSummary) => api.getConfig(c.id), onSuccess: (c) => downloadJson(c.name, configFile(c)), onError: fail });
  const upload = useMutation({
    mutationFn: async (file: File) => api.importConfig(await file.text()),
    onSuccess: (r) => {
      if (r.ok) { setRejection(null); toast.push({ tone: 'success', text: `Imported ${r.name} as a new configuration.` }); refresh(); } else setRejection(r.rejection);
    },
    onError: fail,
  });
  const ask = (c: ConfigSummary) => (draft.schema ? setOpening(c) : open.mutate(c));

  return (
    <Card className="space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 className="font-semibold">Saved configurations</h2>
          <p className="text-[13px] text-muted">Reopen a setup, keep its versions, clone it, or share it as a file. A saved configuration and its seed give the same data again.</p>
        </div>
        <Button size="sm" loading={upload.isPending} onClick={() => picker.current?.click()}><IconUpload /> Open a configuration file</Button>
        <input ref={picker} type="file" accept=".json,application/json" className="sr-only" aria-label="Configuration file" tabIndex={-1} onChange={(e) => { const f = e.target.files?.[0]; if (f) upload.mutate(f); e.target.value = ''; }} />
      </div>
      {rejection && <RejectionCard rejection={rejection} />}
      {list.isPending && <Skeleton className="h-16" label="Loading saved configurations" />}
      {list.isError && <ErrorState error={list.error} onRetry={() => list.refetch()} />}
      {list.data && list.data.length === 0 && <p className="text-sm text-muted">Nothing saved yet. Build a scenario, then use "Save configuration" on the Scenario step.</p>}
      {list.data && list.data.length > 0 && (
        <ul className="divide-y divide-line/60 text-sm">
          {list.data.map((c) => (
            <li key={c.id} className="flex flex-wrap items-center gap-2 py-2">
              <span className="min-w-0 flex-1">
                <span className="font-medium">{c.name}</span>{' '}
                <Badge>{c.mode}</Badge> <Badge tone="info">v{c.version}</Badge>
                <span className="block text-xs text-muted">{c.versions} {c.versions === 1 ? 'version' : 'versions'} · saved {when(c.updated_at)} · {c.entities.join(', ')}{c.parent ? ` · from ${c.parent.name} v${c.parent.version}` : ''}</span>
              </span>
              <span className="whitespace-nowrap">
                <Button size="sm" variant="primary" loading={open.isPending && open.variables?.id === c.id} onClick={() => ask(c)} aria-label={`Open ${c.name}`}>Open</Button>
                <Button size="sm" variant="ghost" onClick={() => clone.mutate(c)} aria-label={`Clone ${c.name}`}>Clone</Button>
                <Button size="sm" variant="ghost" onClick={() => download.mutate(c)} aria-label={`Download ${c.name}`}><IconDownload /></Button>
                <Button size="sm" variant="ghost" onClick={() => setRemoving(c)} aria-label={`Delete ${c.name}`}><IconTrash /></Button>
              </span>
            </li>
          ))}
        </ul>
      )}
      <Dialog open={!!opening} onClose={() => setOpening(null)} title={`Open ${opening?.name}?`}
        footer={<><Button onClick={() => setOpening(null)}>Cancel</Button><Button variant="primary" onClick={() => open.mutate(opening!)}>Open and replace</Button></>}>
        Opening it replaces the schema and scenario you have now.
      </Dialog>
      <Dialog open={!!removing} onClose={() => setRemoving(null)} title={`Delete ${removing?.name}?`}
        footer={<><Button onClick={() => setRemoving(null)}>Keep</Button><Button variant="danger" onClick={() => remove.mutate(removing!)}>Delete all versions</Button></>}>
        Every version of this configuration is removed. Files you downloaded are not affected.
      </Dialog>
    </Card>
  );
}

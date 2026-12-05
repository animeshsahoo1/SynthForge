import { useState } from 'react';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { PanelCard } from '@/app/StepFrame';
import { Button, Input, useToast } from '@/components/ui';
import { IconDownload } from '@/components/icons';
import { api, toApiError } from '@/lib/api';
import { useDraft } from '@/state/draft';
import { configFile, downloadJson } from './files';

/** Scenario step: save what is on screen as a configuration (a new one, or a new version of the one opened), or take it as a file. */
export function SaveBar({ blocked }: { blocked: boolean }) {
  const { draft, dispatch } = useDraft();
  const toast = useToast();
  const qc = useQueryClient();
  const [name, setName] = useState(draft.config?.name ?? '');
  const [note, setNote] = useState('');
  const mode = draft.mode!;
  const save = useMutation({
    mutationFn: (asNew: boolean) => api.saveConfig({ id: asNew ? undefined : draft.config?.id, name: name.trim(), mode, schema: draft.schema!, scenario: draft.scenario!, note: note.trim() || undefined }),
    onSuccess: (r) => {
      dispatch({ type: 'setConfigRef', config: { id: r.id, name: r.name, version: r.version } });
      qc.invalidateQueries({ queryKey: ['configs'] });
      setNote('');
      toast.push({ tone: 'success', text: r.unchanged ? `Nothing changed since version ${r.version} of ${r.name}.` : `Saved ${r.name} as version ${r.version}.` });
    },
    onError: (e) => toast.push({ tone: 'error', text: toApiError(e).message }),
  });
  const has = !!draft.config;
  return (
    <PanelCard title="Configuration" aside={has ? <span className="text-xs text-muted">Opened from {draft.config!.name}, version {draft.config!.version}</span> : undefined}>
      <div className="grid gap-3 sm:grid-cols-2">
        <Input label="Name" value={name} maxLength={80} placeholder="for example Library loans, mixed quality" onChange={(e) => setName(e.target.value)} />
        <Input label="Note for this version (optional)" value={note} maxLength={200} onChange={(e) => setNote(e.target.value)} />
      </div>
      <div className="mt-3 flex flex-wrap gap-2">
        <Button variant="primary" loading={save.isPending} disabled={!name.trim() || blocked || !draft.schema || !draft.scenario} onClick={() => save.mutate(false)}>
          {has ? `Save as version ${draft.config!.version + 1}` : 'Save configuration'}
        </Button>
        {has && <Button loading={save.isPending} disabled={!name.trim() || blocked} onClick={() => save.mutate(true)}>Save as a new configuration</Button>}
        <Button onClick={() => downloadJson(name || draft.schema!.schema_id, configFile({ id: draft.config?.id, name: name.trim() || draft.schema!.schema_id, mode, version: draft.config?.version, schema: draft.schema!, scenario: draft.scenario! }))}>
          <IconDownload /> Download as a file
        </Button>
      </div>
      <p className="mt-2 text-xs text-muted">{blocked ? 'Fix the problems above before saving.' : 'Saving keeps the schema, rules, distributions, defects, volumes and seed together. The same seed makes the same data.'}</p>
    </PanelCard>
  );
}

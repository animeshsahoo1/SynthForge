import { useRef, useState } from 'react';
import { useMutation } from '@tanstack/react-query';
import { Button, Card, Select, useToast } from '@/components/ui';
import { IconLock, IconUpload } from '@/components/icons';
import { ErrorState } from '@/components/feedback';
import { api, type ImportFormat, type ImportResult, type ModeId, type Rejection } from '@/lib/api';
import type { CanonicalSchema } from '@/lib/types';
import { blankSchema } from './schemaOps';

const FORMATS: { id: ImportFormat; label: string; accept: string }[] = [
  { id: 'canonical_json', label: 'Canonical metadata JSON', accept: '.json,application/json' },
  { id: 'sql_ddl', label: 'SQL DDL (CREATE TABLE only)', accept: '.sql,text/plain' },
];

export function RejectionCard({ rejection }: { rejection: Rejection }) {
  const privacy = ['definitions-only', 'no-credentials', 'no-confidential-labels', 'upload-size-limit'].includes(rejection.rule);
  return (
    <div role="alert" className="rounded-md border border-bad/50 bg-bad-bg p-3 text-sm">
      <p className="flex items-center gap-2 font-semibold text-bad">{privacy && <IconLock size={16} />}{privacy ? 'Blocked by the privacy gate' : 'Could not import this file'}</p>
      <p className="mt-1">{rejection.message}</p>
      <p className="mt-1 font-mono text-xs text-muted">rule: {rejection.rule}{rejection.location ? ` · ${rejection.location}` : ''}</p>
    </div>
  );
}

export function ImportPanel({ mode, onSchema }: { mode: ModeId; onSchema: (s: CanonicalSchema, source: { kind: 'sample' | 'upload' | 'designed'; name: string }) => void }) {
  const [format, setFormat] = useState<ImportFormat>('canonical_json');
  const [drag, setDrag] = useState(false);
  const [rejection, setRejection] = useState<Rejection | null>(null);
  const input = useRef<HTMLInputElement>(null);
  const toast = useToast();

  const imp = useMutation({
    mutationFn: async (file: File): Promise<{ result: ImportResult; name: string }> => ({ result: await api.importSchema({ name: file.name, text: await file.text(), format }), name: file.name }),
    onSuccess: ({ result, name }) => {
      if (result.ok) { setRejection(null); onSchema(result.schema, { kind: 'upload', name }); toast.push({ tone: 'success', text: `Imported ${name}.` }); }
      else setRejection(result.rejection);
    },
  });
  const sample = useMutation({
    mutationFn: () => api.getSampleSchema(mode),
    onSuccess: (s) => { setRejection(null); onSchema(s, { kind: 'sample', name: s.title ?? s.schema_id }); toast.push({ tone: 'success', text: 'Loaded the bundled sample schema.' }); },
  });
  const pick = (files: FileList | null) => { const f = files?.[0]; if (f) imp.mutate(f); };
  const fmt = FORMATS.find((x) => x.id === format)!;

  return (
    <Card className="space-y-3">
      <div>
        <h2 className="font-semibold">Bring a schema</h2>
        <p className="text-[13px] text-muted">Definitions only. Records, credentials and confidential labels are refused, with the reason shown.</p>
      </div>
      <Select label="File format" value={format} onChange={(e) => { setFormat(e.target.value as ImportFormat); setRejection(null); }}>
        {FORMATS.map((f) => <option key={f.id} value={f.id}>{f.label}</option>)}
      </Select>
      <div
        onDragOver={(e) => { e.preventDefault(); setDrag(true); }} onDragLeave={() => setDrag(false)}
        onDrop={(e) => { e.preventDefault(); setDrag(false); pick(e.dataTransfer.files); }}
        className={`grid place-items-center rounded-lg border-2 border-dashed px-4 py-6 text-center ${drag ? 'border-primary bg-surface-2' : 'border-line'}`}
      >
        <IconUpload size={22} />
        <p className="mt-1 text-sm">Drop a file here or</p>
        <Button className="mt-2" size="sm" loading={imp.isPending} onClick={() => input.current?.click()}>Choose file</Button>
        <input ref={input} type="file" accept={fmt.accept} className="sr-only" aria-label="Schema file" tabIndex={-1} onChange={(e) => { pick(e.target.files); e.target.value = ''; }} />
        <p className="mt-2 text-xs text-muted">{fmt.label} · up to 1 MB</p>
      </div>
      {imp.isPending && <p role="status" className="text-sm text-muted">Checking the file against the privacy gate…</p>}
      {rejection && <RejectionCard rejection={rejection} />}
      {imp.isError && <ErrorState error={imp.error} onRetry={() => imp.reset()} />}
      <div className="flex flex-wrap gap-2 border-t border-line pt-3">
        <Button variant="primary" loading={sample.isPending} onClick={() => sample.mutate()}>Load bundled sample</Button>
        <Button onClick={() => { setRejection(null); onSchema(blankSchema(), { kind: 'designed', name: 'Blank schema' }); }}>Design from scratch</Button>
      </div>
      {sample.isError && <ErrorState error={sample.error} onRetry={() => sample.mutate()} />}
    </Card>
  );
}

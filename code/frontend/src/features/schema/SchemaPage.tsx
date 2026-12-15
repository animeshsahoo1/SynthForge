import { useMemo } from 'react';
import { StepFrame } from '@/app/StepFrame';
import { Badge, Button, Card, useToast } from '@/components/ui';
import { EmptyState } from '@/components/feedback';
import { IconCheck, IconDownload } from '@/components/icons';
import { useDraft } from '@/state/draft';
import { validateSchema } from '@/lib/validation';
import { ImportPanel } from './ImportPanel';
import { Designer } from './Designer';
import { RelationshipsPanel } from './RelationshipsPanel';
import { RulesPanel } from './RulesPanel';

export function SchemaPage() {
  const { draft, dispatch } = useDraft();
  const toast = useToast();
  const schema = draft.schema;
  const issues = useMemo(() => validateSchema(schema), [schema]);
  const mode = draft.mode!; // StepGuard guarantees a mode
  const json = useMemo(() => (schema ? JSON.stringify(schema, null, 2) : ''), [schema]);
  const download = () => {
    const url = URL.createObjectURL(new Blob([json], { type: 'application/json' }));
    const a = Object.assign(document.createElement('a'), { href: url, download: `${schema!.schema_id}.canonical.json` });
    a.click(); URL.revokeObjectURL(url);
  };
  return (
    <StepFrame id="schema">
      <div className="grid grid-cols-[minmax(0,1fr)] gap-4 lg:grid-cols-[22rem_minmax(0,1fr)]">
        <div className="min-w-0 lg:sticky lg:top-24 lg:self-start"><ImportPanel mode={mode} onSchema={(s, source) => dispatch({ type: 'setSchema', schema: s, source })} /></div>
        <div className="min-w-0 space-y-4">
          {!schema ? (
            <EmptyState title="No schema yet">Load the bundled sample for this mode, upload a canonical JSON file, or design one from scratch. Your schema appears here for editing.</EmptyState>
          ) : (
            <>
              <Card className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
                <div className="min-w-0">
                  <p className="truncate font-semibold">{schema.title ?? schema.schema_id}</p>
                  <p className="mt-0.5 flex flex-wrap gap-x-2 gap-y-0.5 text-xs text-muted">{draft.schemaSource && <span className="max-w-full truncate">Source: {draft.schemaSource.kind} ({draft.schemaSource.name})</span>}<span>· {schema.entities.length} entities</span><span>· {schema.relationships.length} relationships</span><span>· {schema.rules.length} rules</span></p>
                </div>
                <div className="flex flex-none flex-wrap items-center gap-2">
                {issues.length === 0 ? <Badge tone="ok"><IconCheck size={12} /> Valid</Badge> : <Badge tone="bad">{issues.length} {issues.length === 1 ? 'issue' : 'issues'}</Badge>}
                <Button size="sm" onClick={download}><IconDownload /> Download JSON</Button>
                <Button size="sm" variant="danger" onClick={() => { dispatch({ type: 'clearSchema' }); toast.push({ tone: 'success', text: 'Schema removed. Load or design another one.' }); }}>Remove schema</Button>
                <Button size="sm" onClick={() => navigator.clipboard?.writeText(json).then(() => toast.push({ tone: 'success', text: 'Schema copied.' }))}>Copy JSON</Button>
                </div>
              </Card>
              {issues.length > 0 && (
                <div role="alert" className="rounded-md border border-bad/50 bg-bad-bg p-3 text-[13px] text-bad">
                  <strong>Fix these before continuing:</strong>
                  <ul className="ml-4 mt-1 list-disc">{issues.slice(0, 8).map((i) => <li key={i.path + i.message}><span className="font-mono">{i.path}</span>: {i.message}</li>)}</ul>
                  {issues.length > 8 && <p className="mt-1">…and {issues.length - 8} more.</p>}
                </div>
              )}
              <Designer schema={schema} issues={issues} onChange={(s) => dispatch({ type: 'patchSchema', schema: s })} />
              <RelationshipsPanel schema={schema} onChange={(s) => dispatch({ type: 'patchSchema', schema: s })} />
              <RulesPanel schema={schema} onChange={(s) => dispatch({ type: 'patchSchema', schema: s })} />
              <details className="sf-card px-5 py-4">
                <summary className="cursor-pointer text-[15px] font-semibold tracking-tight">Canonical JSON (read-only mirror)</summary>
                <pre tabIndex={0} className="mt-3 max-h-80 overflow-auto rounded-lg bg-surface-2 p-4 font-mono text-xs leading-relaxed">{json}</pre>
              </details>
            </>
          )}
        </div>
      </div>
    </StepFrame>
  );
}

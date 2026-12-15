import { useState } from 'react';
import { Badge, Button, Card, Checkbox, Dialog, EmptyStateSlot, Input } from './designerUi';
import { IconPlus, IconTrash } from '@/components/icons';
import type { CanonicalSchema, Field } from '@/lib/types';
import type { Issue } from '@/lib/validation';
import { FieldEditor } from './FieldEditor';
import { addEntity, describeConstraints, newField, patchEntity, removeEntity, removeField, renameEntity, setField, togglePk } from './schemaOps';

interface Props { schema: CanonicalSchema; issues: Issue[]; onChange: (s: CanonicalSchema) => void }

/** Visual schema designer: entities, fields, types, constraints, keys. */
export function Designer({ schema, issues, onChange }: Props) {
  const [active, setActive] = useState(schema.entities[0]?.name ?? '');
  const entity = schema.entities.find((e) => e.name === active) ?? schema.entities[0];
  const [editing, setEditing] = useState<{ index: number | null; field: Field } | null>(null);
  const [removing, setRemoving] = useState<string | null>(null);
  const errFor = (field?: string) => issues.filter((i) => i.entity === entity?.name && i.field === field);

  if (!entity) {
    return <EmptyStateSlot onAdd={() => { const s = addEntity(schema); onChange(s); setActive(s.entities[s.entities.length - 1]!.name); }} />;
  }
  return (
    <Card className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="font-semibold">Schema designer</h2>
        <Button size="sm" onClick={() => { const s = addEntity(schema); onChange(s); setActive(s.entities[s.entities.length - 1]!.name); }}><IconPlus /> Add entity</Button>
      </div>
      <div role="tablist" aria-label="Entities" className="flex w-fit max-w-full gap-1 overflow-x-auto rounded-full bg-surface-3/80 p-1">
        {schema.entities.map((e) => {
          const bad = issues.some((i) => i.entity === e.name);
          return (
            <button key={e.name} role="tab" aria-selected={e.name === entity.name} onClick={() => setActive(e.name)}
              className={`whitespace-nowrap rounded-full px-3.5 py-1.5 text-[13px] font-medium transition-[background-color,color,box-shadow] duration-150 ${e.name === entity.name ? 'bg-surface text-ink shadow-sf-sm' : 'text-muted hover:text-ink'}`}>
              {e.name}{bad && <span className="ml-1 text-bad" aria-label="has errors">▲</span>}
            </button>
          );
        })}
      </div>
      <div className="grid gap-3 sm:grid-cols-[minmax(0,1fr)_minmax(0,2fr)_auto] sm:items-end">
        <Input label="Entity name" value={entity.name} error={issues.find((i) => i.entity === entity.name && !i.field && /name/i.test(i.message))?.message}
          onChange={(e) => { const n = renameEntity(schema, entity.name, e.target.value); onChange(n); setActive(e.target.value); }} />
        <Input label="Description" value={entity.description ?? ''} onChange={(e) => onChange(patchEntity(schema, entity.name, { description: e.target.value }))} />
        <Button variant="danger" className="whitespace-nowrap" onClick={() => setRemoving(entity.name)} disabled={schema.entities.length < 2} title={schema.entities.length < 2 ? 'A schema needs at least one entity' : undefined}><IconTrash /> Remove entity</Button>
      </div>
      <div className="overflow-x-auto">
        <table className="w-full min-w-[40rem] table-fixed text-left text-sm">
          <colgroup><col className="w-14" /><col className="w-[30%]" /><col className="w-24" /><col className="w-16" /><col /><col className="w-28" /></colgroup>
          <caption className="sr-only">Fields of {entity.name}</caption>
          <thead className="border-b border-line text-xs text-muted"><tr><th className="px-2 py-2 font-medium">Key</th><th className="px-2 font-medium">Name</th><th className="px-2 font-medium">Type</th><th className="px-2 font-medium">Req.</th><th className="px-2 font-medium">Constraints</th><th className="px-2"><span className="sr-only">Actions</span></th></tr></thead>
          <tbody>
            {entity.fields.map((f, i) => {
              const errs = errFor(f.name);
              return (
                <tr key={`${f.name}-${i}`} className={`border-b border-line/60 ${errs.length ? 'bg-bad-bg' : ''}`}>
                  <td className="px-2 py-1.5 align-middle"><Checkbox aria-label={`Primary key: ${f.name}`} checked={!!entity.primary_key?.includes(f.name)} onChange={() => onChange(togglePk(schema, entity.name, f.name))} label="" /></td>
                  <td className="truncate px-2 align-middle font-mono">{f.name}{errs.length > 0 && <span className="ml-1 text-bad" title={errs.map((e) => e.message).join(' ')} aria-label={errs.map((e) => e.message).join(' ')}>▲</span>}</td>
                  <td className="px-2 align-middle"><Badge>{f.type}</Badge></td>
                  <td className="px-2 align-middle">{f.required ? 'Yes' : '—'}</td>
                  <td className="px-2 align-middle text-xs text-muted">{describeConstraints(f)}</td>
                  <td className="whitespace-nowrap px-2 text-right align-middle"><span className="inline-flex items-center justify-end gap-1">
                    <Button size="sm" variant="ghost" onClick={() => setEditing({ index: i, field: f })} aria-label={`Edit field ${f.name}`}>Edit</Button>
                    <Button size="sm" variant="ghost" onClick={() => onChange(removeField(schema, entity.name, i))} aria-label={`Remove field ${f.name}`}><IconTrash /></Button>
                  </span></td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      <Button size="sm" onClick={() => setEditing({ index: null, field: newField(entity.fields.map((f) => f.name)) })}><IconPlus /> Add field</Button>

      {editing && (
        <FieldEditor key={`${entity.name}-${editing.index}-${editing.field.name}`} open isNew={editing.index === null} entityName={entity.name} initial={editing.field} onClose={() => setEditing(null)}
          onSave={(f) => { onChange(setField(schema, entity.name, editing.index, f)); setEditing(null); }} />
      )}
      <Dialog open={!!removing} onClose={() => setRemoving(null)} title={`Remove ${removing}?`}
        footer={<><Button onClick={() => setRemoving(null)}>Cancel</Button><Button variant="danger" onClick={() => { const s = removeEntity(schema, removing!); onChange(s); setActive(s.entities[0]?.name ?? ''); setRemoving(null); }}>Remove</Button></>}>
        Relationships and rules that use this entity are removed too.
      </Dialog>
    </Card>
  );
}

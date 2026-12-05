import { useState } from 'react';
import { Badge, Button, Card, Checkbox, Dialog, Input, Select } from '@/components/ui';
import { IconPlus, IconTrash } from '@/components/icons';
import type { CanonicalSchema, Relationship } from '@/lib/types';
import { relationshipProblem } from '@/lib/validation';
import { nextId, removeRelationship, saveRelationship } from './schemaOps';

const CARDINALITY = [
  { id: 'one_to_many', label: 'One to many (one parent row, many child rows)' },
  { id: 'one_to_one', label: 'One to one (at most one child row per parent)' },
];

/** Keys, cardinality and optional parent between two entities (requirement 4). */
export function RelationshipsPanel({ schema, onChange }: { schema: CanonicalSchema; onChange: (s: CanonicalSchema) => void }) {
  const [editing, setEditing] = useState<{ replace?: string; rel: Relationship } | null>(null);
  const canAdd = schema.entities.length >= 2;
  const add = () => {
    const [parent, child] = [schema.entities[0]!, schema.entities[1]!];
    setEditing({ rel: { relationship_id: nextId('REL', schema.relationships.map((r) => r.relationship_id)), parent: parent.name, child: child.name,
      parent_key: [...(parent.primary_key ?? [])], child_key: [], cardinality: 'one_to_many', optional_parent: false } });
  };
  return (
    <Card>
      <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
        <h2 className="font-semibold">Relationships</h2>
        <Button size="sm" onClick={add} disabled={!canAdd} title={canAdd ? undefined : 'Add a second entity first'}><IconPlus /> Add relationship</Button>
      </div>
      {schema.relationships.length === 0
        ? <p className="text-sm text-muted">No relationships. Add one to link a child entity to its parent through a foreign key; generated rows then keep referential integrity.</p>
        : (
          <ul className="space-y-1.5 text-sm">
            {schema.relationships.map((r) => (
              <li key={r.relationship_id} className="flex flex-wrap items-center gap-2">
                <span className="font-mono">{r.relationship_id}</span>
                <span>{r.parent}.{(r.parent_key ?? []).join('+')} → {r.child}.{(r.child_key ?? []).join('+')}</span>
                <Badge>{r.cardinality}</Badge>{r.optional_parent && <Badge tone="info">optional parent</Badge>}
                <span className="ml-auto whitespace-nowrap">
                  <Button size="sm" variant="ghost" aria-label={`Edit relationship ${r.relationship_id}`} onClick={() => setEditing({ replace: r.relationship_id, rel: r })}>Edit</Button>
                  <Button size="sm" variant="ghost" aria-label={`Remove relationship ${r.relationship_id}`} onClick={() => onChange(removeRelationship(schema, r.relationship_id))}><IconTrash /></Button>
                </span>
              </li>
            ))}
          </ul>
        )}
      {editing && (
        <RelationshipEditor key={editing.replace ?? 'new'} schema={schema} initial={editing.rel} isNew={!editing.replace} onClose={() => setEditing(null)}
          onSave={(rel) => { onChange(saveRelationship(schema, rel, editing.replace)); setEditing(null); }} />
      )}
    </Card>
  );
}

function KeyPicker({ legend, fields, value, onChange }: { legend: string; fields: string[]; value: string[]; onChange: (v: string[]) => void }) {
  return (
    <fieldset className="rounded-md border border-line p-2">
      <legend className="px-1 text-[13px] font-medium">{legend}</legend>
      <div className="flex flex-wrap gap-x-4">
        {fields.map((f) => (
          <Checkbox key={f} label={f} checked={value.includes(f)}
            onChange={(e) => onChange(fields.filter((x) => (x === f ? e.target.checked : value.includes(x))))} />
        ))}
      </div>
    </fieldset>
  );
}

function RelationshipEditor({ schema, initial, isNew, onSave, onClose }: { schema: CanonicalSchema; initial: Relationship; isNew: boolean; onSave: (r: Relationship) => void; onClose: () => void }) {
  const [r, setR] = useState<Relationship>(initial);
  const namesOf = (entity: string) => schema.entities.find((e) => e.name === entity)?.fields.map((f) => f.name) ?? [];
  const taken = schema.relationships.filter((x) => x.relationship_id !== initial.relationship_id).some((x) => x.relationship_id === r.relationship_id);
  const problem = taken ? 'This id is already used.' : relationshipProblem(r, schema);
  const pickEntity = (side: 'parent' | 'child', name: string) => {
    const entity = schema.entities.find((e) => e.name === name);
    setR((x) => ({ ...x, [side]: name, [`${side}_key`]: side === 'parent' ? [...(entity?.primary_key ?? [])] : [] }));
  };
  return (
    <Dialog wide open onClose={onClose} title={isNew ? 'New relationship' : `Edit relationship ${initial.relationship_id}`}
      footer={<><Button onClick={onClose}>Cancel</Button><Button variant="primary" disabled={!!problem} onClick={() => onSave({ ...r, description: r.description || `${r.child} rows belong to a ${r.parent}.` })}>Save relationship</Button></>}>
      <div className="grid gap-3 sm:grid-cols-2">
        <Input label="Id" value={r.relationship_id} onChange={(e) => setR({ ...r, relationship_id: e.target.value.trim() })} required />
        <Select label="Cardinality" value={r.cardinality} onChange={(e) => setR({ ...r, cardinality: e.target.value })}>{CARDINALITY.map((c) => <option key={c.id} value={c.id}>{c.label}</option>)}</Select>
        <Select label="Parent entity (the one side)" value={r.parent} onChange={(e) => pickEntity('parent', e.target.value)}>{schema.entities.map((e) => <option key={e.name}>{e.name}</option>)}</Select>
        <Select label="Child entity (holds the foreign key)" value={r.child} onChange={(e) => pickEntity('child', e.target.value)}>{schema.entities.map((e) => <option key={e.name}>{e.name}</option>)}</Select>
        <KeyPicker legend={`Key in ${r.parent} (usually its primary key)`} fields={namesOf(r.parent)} value={r.parent_key ?? []} onChange={(v) => setR({ ...r, parent_key: v })} />
        <KeyPicker legend={`Foreign key in ${r.child}`} fields={namesOf(r.child)} value={r.child_key ?? []} onChange={(v) => setR({ ...r, child_key: v })} />
        <Checkbox className="sm:col-span-2" label="Optional parent" hint="A child may have no parent (its foreign key can be empty)." checked={!!r.optional_parent} onChange={(e) => setR({ ...r, optional_parent: e.target.checked })} />
        <Input className="sm:col-span-2" label="Description" value={r.description ?? ''} onChange={(e) => setR({ ...r, description: e.target.value })} />
      </div>
      {problem && <p role="alert" className="mt-3 rounded-md bg-bad-bg px-3 py-2 text-[13px] text-bad">{problem}</p>}
    </Dialog>
  );
}

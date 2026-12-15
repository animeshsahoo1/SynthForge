import { useState } from 'react';
import { Badge, Button, Card, Checkbox, Dialog, Select } from '@/components/ui';
import { IconPlus, IconTrash } from '@/components/icons';
import type { CanonicalSchema, Relationship } from '@/lib/types';
import { relationshipProblem } from '@/lib/validation';
import { nextId, removeRelationship, saveRelationship } from './schemaOps';

const CARDINALITY = [
  { id: 'one_to_many', label: '1 → many' },
  { id: 'one_to_one', label: '1 → 1' },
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

/** Best guess at the keys: the parent's primary key (or its first *_id / id field), and same-named fields in the child. */
function guessKeys(schema: CanonicalSchema, parent: string, child: string, parentKey?: string[]) {
  const fieldsOf = (n: string) => schema.entities.find((e) => e.name === n)?.fields.map((f) => f.name) ?? [];
  const pf = fieldsOf(parent), cf = fieldsOf(child);
  const pk = parentKey?.length ? parentKey : schema.entities.find((e) => e.name === parent)?.primary_key?.length
    ? [...schema.entities.find((e) => e.name === parent)!.primary_key!]
    : [pf.find((f) => f === 'id' || f.endsWith('_id'))].filter((f): f is string => !!f);
  const ck = pk.every((k) => cf.includes(k)) ? [...pk] : [];
  return { parent_key: pk, child_key: ck };
}

/** A key field picker; a composite key shows as one joined option so it survives editing. */
function KeySelect({ label, fields, value, onChange }: { label: string; fields: string[]; value: string[]; onChange: (v: string[]) => void }) {
  const joined = value.join(' + ');
  return (
    <Select label={label} value={joined} onChange={(e) => onChange(e.target.value ? e.target.value.split(' + ') : [])}>
      <option value="">Choose a field</option>
      {value.length > 1 && <option value={joined}>{joined}</option>}
      {fields.map((f) => <option key={f} value={f}>{f}</option>)}
    </Select>
  );
}

function RelationshipEditor({ schema, initial, isNew, onSave, onClose }: { schema: CanonicalSchema; initial: Relationship; isNew: boolean; onSave: (r: Relationship) => void; onClose: () => void }) {
  const [r, setR] = useState<Relationship>(() => (isNew ? { ...initial, ...guessKeys(schema, initial.parent, initial.child) } : initial));
  const names = schema.entities.map((e) => e.name);
  const namesOf = (entity: string) => schema.entities.find((e) => e.name === entity)?.fields.map((f) => f.name) ?? [];
  const problem = relationshipProblem(r, schema);
  const pickEntity = (side: 'parent' | 'child', name: string) => setR((x) => {
    const next = { ...x, [side]: name };
    return { ...next, ...guessKeys(schema, next.parent, next.child, side === 'child' ? x.parent_key : undefined) };
  });
  const entityOptions = names.map((n) => <option key={n}>{n}</option>);
  return (
    <Dialog wide open onClose={onClose} title={isNew ? 'New relationship' : `Edit relationship ${initial.relationship_id}`}
      footer={<><Button onClick={onClose}>Cancel</Button><Button variant="primary" disabled={!!problem} onClick={() => onSave({ ...r, description: r.description || `${r.child} rows belong to a ${r.parent}.` })}>Save relationship</Button></>}>
      <div className="grid grid-cols-1 gap-x-3 gap-y-3 sm:grid-cols-[1fr_7.5rem_1fr]">
        <Select label="Parent" value={r.parent} onChange={(e) => pickEntity('parent', e.target.value)}>{entityOptions}</Select>
        <Select label="Type" value={r.cardinality} onChange={(e) => setR({ ...r, cardinality: e.target.value })}>
          {CARDINALITY.map((c) => <option key={c.id} value={c.id}>{c.label}</option>)}
        </Select>
        <Select label="Child" value={r.child} onChange={(e) => pickEntity('child', e.target.value)}>{entityOptions}</Select>
        <KeySelect label={`${r.parent} key`} fields={namesOf(r.parent)} value={r.parent_key ?? []} onChange={(v) => setR({ ...r, parent_key: v })} />
        <div className="hidden items-end justify-center pb-2.5 text-muted sm:flex" aria-hidden>=</div>
        <KeySelect label={`${r.child} key`} fields={namesOf(r.child)} value={r.child_key ?? []} onChange={(v) => setR({ ...r, child_key: v })} />
      </div>
      <div className="mt-4 flex min-h-8 flex-wrap items-center justify-between gap-2">
        <Checkbox label="Parent is optional" checked={!!r.optional_parent} onChange={(e) => setR({ ...r, optional_parent: e.target.checked })} />
        {problem && <p role="alert" className="text-[13px] text-muted">{problem.charAt(0).toUpperCase() + problem.slice(1)}</p>}
      </div>
    </Dialog>
  );
}

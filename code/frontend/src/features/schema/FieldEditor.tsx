import { useMemo, useState } from 'react';
import { Button, Checkbox, Dialog, Input, Select } from '@/components/ui';
import { IconPlus, IconTrash } from '@/components/icons';
import { FIELD_TYPES, type Field, type FieldType } from '@/lib/types';
import { validateSchema } from '@/lib/validation';

const NUMERIC: FieldType[] = ['integer', 'decimal'];
const TEXTUAL: FieldType[] = ['string', 'text', 'email', 'url'];
const ITEM_TYPES = ['string', 'integer', 'decimal', 'boolean', 'category', 'date', 'uuid'];
const SCALARS = FIELD_TYPES.filter((t) => t !== 'object' && t !== 'array');
const num = (v: string): number | undefined => (v.trim() === '' || Number.isNaN(Number(v)) ? undefined : Number(v));

function omit<K extends keyof Field>(f: Field, ...keys: K[]): Field {
  const c = { ...f };
  for (const k of keys) delete c[k];
  return c;
}

/** Visual editor for a single field (all requirement-3 types, constraints, nested objects, arrays). */
export function FieldEditor({ open, initial, entityName, isNew, onSave, onClose }: { open: boolean; initial: Field; entityName: string; isNew?: boolean; onSave: (f: Field) => void; onClose: () => void }) {
  const [f, setF] = useState<Field>(initial);
  const set = (patch: Partial<Field>) => setF((x) => ({ ...x, ...patch }));
  const unset = (...k: (keyof Field)[]) => setF((x) => omit(x, ...k));
  const issues = useMemo(() => validateSchema({ schema_id: 'tmp', entities: [{ name: entityName || 'e', fields: [f] }], relationships: [], rules: [] }), [f, entityName]);
  const changeType = (t: FieldType) => { setEnumText(''); setF((x) => {
    const base = omit(x, 'min', 'max', 'min_length', 'max_length', 'pattern', 'enum', 'items', 'fields', 'min_items', 'max_items', 'scale');
    const next: Field = { ...base, type: t };
    if (t === 'array') next.items = { type: 'string' };
    if (t === 'object') next.fields = [{ name: 'child_1', type: 'string', required: false }];
    return next;
  }); };
  const [enumText, setEnumText] = useState((initial.enum ?? []).join('\n'));
  const isNum = NUMERIC.includes(f.type);
  const isText = TEXTUAL.includes(f.type);
  const isDate = f.type === 'date' || f.type === 'timestamp';
  return (
    <Dialog wide open={open} onClose={onClose} title={isNew ? 'New field' : `Edit field: ${initial.name}`}
      footer={<><Button onClick={onClose}>Cancel</Button><Button variant="primary" disabled={issues.length > 0} onClick={() => onSave(f)}>Save field</Button></>}>
      <div className="grid gap-3 sm:grid-cols-2">
        <Input label="Name" value={f.name} onChange={(e) => set({ name: e.target.value })} required />
        <Select label="Type" value={f.type} onChange={(e) => changeType(e.target.value as FieldType)}>{FIELD_TYPES.map((t) => <option key={t}>{t}</option>)}</Select>
        <Input className="sm:col-span-2" label="Description" value={f.description ?? ''} onChange={(e) => (e.target.value ? set({ description: e.target.value }) : unset('description'))} />
        <Checkbox label="Required" checked={!!f.required} onChange={(e) => set({ required: e.target.checked })} />
        <Checkbox label="Unique" checked={!!f.unique} onChange={(e) => (e.target.checked ? set({ unique: true }) : unset('unique'))} />
        {(isNum || isDate) && <>
          <Input label="Minimum" hint={isDate ? 'YYYY-MM-DD or timestamp' : undefined} value={f.min === undefined ? '' : String(f.min)} onChange={(e) => { const v = isDate ? e.target.value : num(e.target.value); v === undefined || v === '' ? unset('min') : set({ min: v }); }} />
          <Input label="Maximum" value={f.max === undefined ? '' : String(f.max)} onChange={(e) => { const v = isDate ? e.target.value : num(e.target.value); v === undefined || v === '' ? unset('max') : set({ max: v }); }} />
        </>}
        {f.type === 'decimal' && <Input label="Scale (decimal places)" inputMode="numeric" value={f.scale === undefined ? '' : String(f.scale)} onChange={(e) => { const v = num(e.target.value); v === undefined ? unset('scale') : set({ scale: v }); }} />}
        {isText && <>
          <Input label="Minimum length" inputMode="numeric" value={f.min_length === undefined ? '' : String(f.min_length)} onChange={(e) => { const v = num(e.target.value); v === undefined ? unset('min_length') : set({ min_length: v }); }} />
          <Input label="Maximum length" inputMode="numeric" value={f.max_length === undefined ? '' : String(f.max_length)} onChange={(e) => { const v = num(e.target.value); v === undefined ? unset('max_length') : set({ max_length: v }); }} />
          <Input className="sm:col-span-2" label="Pattern (regular expression)" value={f.pattern ?? ''} onChange={(e) => (e.target.value ? set({ pattern: e.target.value }) : unset('pattern'))} />
        </>}
        {(f.type === 'category' || (f.type === 'array' && f.items?.type === 'category')) && (
          <div className="sm:col-span-2">
            <label htmlFor="enum-values" className="mb-1 block text-[13px] font-medium">Allowed values (one per line)</label>
            <textarea id="enum-values" rows={4} className="w-full rounded-md border border-line bg-surface px-3 py-2 font-mono text-sm" value={enumText} onChange={(e) => { setEnumText(e.target.value); const v = e.target.value.split(/\r?\n/).map((x) => x.trim()).filter(Boolean); v.length ? set({ enum: v }) : unset('enum'); }} />
          </div>
        )}
        {f.type === 'array' && <>
          <Select label="Item type" value={f.items?.type ?? 'string'} onChange={(e) => set({ items: { type: e.target.value } })}>{ITEM_TYPES.map((t) => <option key={t}>{t}</option>)}</Select>
          <span />
          <Input label="Minimum items" inputMode="numeric" value={f.min_items === undefined ? '' : String(f.min_items)} onChange={(e) => { const v = num(e.target.value); v === undefined ? unset('min_items') : set({ min_items: v }); }} />
          <Input label="Maximum items" inputMode="numeric" value={f.max_items === undefined ? '' : String(f.max_items)} onChange={(e) => { const v = num(e.target.value); v === undefined ? unset('max_items') : set({ max_items: v }); }} />
        </>}
        {f.type === 'object' && (
          <fieldset className="sm:col-span-2 rounded-md border border-line p-3">
            <legend className="px-1 text-[13px] font-medium">Nested fields</legend>
            <ul className="space-y-2">
              {(f.fields ?? []).map((c, i) => (
                <li key={i} className="grid grid-cols-[1fr_8rem_auto_auto] items-end gap-2">
                  <Input label={`Nested ${i + 1} name`} value={c.name} onChange={(e) => set({ fields: f.fields!.map((x, j) => (j === i ? { ...x, name: e.target.value } : x)) })} />
                  <Select label="Type" value={c.type} onChange={(e) => set({ fields: f.fields!.map((x, j) => (j === i ? { ...x, type: e.target.value as FieldType } : x)) })}>{SCALARS.map((t) => <option key={t}>{t}</option>)}</Select>
                  <Checkbox label="Req." checked={!!c.required} onChange={(e) => set({ fields: f.fields!.map((x, j) => (j === i ? { ...x, required: e.target.checked } : x)) })} />
                  <Button size="sm" variant="ghost" aria-label={`Remove nested field ${c.name}`} onClick={() => set({ fields: f.fields!.filter((_, j) => j !== i) })}><IconTrash /></Button>
                </li>
              ))}
            </ul>
            <Button size="sm" className="mt-2" onClick={() => set({ fields: [...(f.fields ?? []), { name: `child_${(f.fields?.length ?? 0) + 1}`, type: 'string', required: false }] })}><IconPlus /> Add nested field</Button>
          </fieldset>
        )}
        <Input className="sm:col-span-2" label="Default value" value={f.default === undefined ? '' : String(f.default)} onChange={(e) => (e.target.value === '' ? unset('default') : set({ default: f.type === 'boolean' ? e.target.value === 'true' : isNum ? num(e.target.value) ?? e.target.value : e.target.value }))} />
      </div>
      {issues.length > 0 && (
        <ul role="alert" className="mt-3 list-disc rounded-md bg-bad-bg px-6 py-2 text-[13px] text-bad">{issues.map((i) => <li key={i.path + i.message}>{i.message}</li>)}</ul>
      )}
    </Dialog>
  );
}

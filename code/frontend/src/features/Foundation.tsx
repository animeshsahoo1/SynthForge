import { useState } from 'react';
import { Badge, Button, Card, Dialog, Input, Popover, Select, Skeleton, Tabs, TabPanel, Tooltip, useToast } from '@/components/ui';
import { ClassGlyph, IconDownload } from '@/components/icons';
import { EmptyState, ErrorState } from '@/components/feedback';
import { Stepper, type StepStatus } from '@/components/Stepper';
import { CLASSES, type RecordClass } from '@/lib/classes';
import { STEPS, type StepId } from '@/lib/journey';
import { ApiError } from '@/lib/api';
import { getTheme, setTheme } from '@/lib/theme';

/** Reference page for design tokens and primitives (kept for development; reachable at #/foundation). */
export function Foundation() {
  const [tab, setTab] = useState('a');
  const [open, setOpen] = useState(false);
  const [dark, setDark] = useState(getTheme() === 'dark');
  const [cur, setCur] = useState<StepId>('scenario');
  const toast = useToast();
  const status = Object.fromEntries(STEPS.map((s, i) => [s.id, s.id === cur ? 'current' : i < STEPS.findIndex((x) => x.id === cur) ? 'complete' : i === STEPS.findIndex((x) => x.id === cur) + 1 ? 'available' : 'blocked'])) as Record<StepId, StepStatus>;
  return (
    <div className="mx-auto max-w-5xl space-y-6 p-4">
      <header className="flex flex-wrap items-center justify-between gap-2">
        <h1 className="text-2xl font-semibold">SynthForge foundation</h1>
        <Button onClick={() => { const n = !dark; setDark(n); setTheme(n ? 'dark' : 'light'); }} aria-pressed={dark}>{dark ? 'Dark' : 'Light'} theme</Button>
      </header>
      <Card><h2 className="mb-2 font-semibold">Eight-step indicator</h2><Stepper current={cur} status={status} onNavigate={setCur} /></Card>
      <Card>
        <h2 className="mb-2 font-semibold">Record classes (glyph + label + colour)</h2>
        <ul className="flex flex-wrap gap-3">
          {(Object.keys(CLASSES) as RecordClass[]).map((c) => (
            <li key={c} className="flex items-center gap-2 rounded-md border border-line px-3 py-1.5"><ClassGlyph cls={c} /><span>{CLASSES[c].label}</span><span className="text-xs text-muted">{CLASSES[c].meaning}</span></li>
          ))}
        </ul>
      </Card>
      <Card className="space-y-3">
        <h2 className="font-semibold">Controls</h2>
        <div className="flex flex-wrap gap-2">
          <Button variant="primary">Primary</Button><Button>Secondary</Button><Button variant="ghost">Ghost</Button><Button variant="danger">Danger</Button>
          <Button loading>Loading</Button><Button disabled>Disabled</Button>
          <Button onClick={() => toast.push({ tone: 'success', text: 'Saved draft configuration.' })}><IconDownload /> Toast</Button>
          <Button onClick={() => setOpen(true)}>Open dialog</Button>
          <Tooltip text="Tooltips open on hover and keyboard focus."><Button>Tooltip</Button></Tooltip>
          <Popover label="Details" trigger={({ props }) => <Button {...props}>Popover</Button>}>Popovers hold longer explanations such as defect details.</Popover>
        </div>
        <div className="grid gap-3 sm:grid-cols-2">
          <Input label="Seed" hint="Same seed gives the same data." defaultValue="20261125" />
          <Input label="Volume" error="Enter a whole number from 1 to 1,000,000." defaultValue="-3" />
          <Select label="Profile" defaultValue="mixed"><option value="mixed">Mixed quality</option><option>Valid</option></Select>
          <div className="flex items-end gap-2"><Badge>neutral</Badge><Badge tone="ok">ok</Badge><Badge tone="bad">bad</Badge><Badge tone="warn">warn</Badge><Badge tone="info">info</Badge></div>
        </div>
        <Tabs label="Example tabs" value={tab} onChange={setTab} tabs={[{ id: 'a', label: 'Overview' }, { id: 'b', label: 'Ledger' }, { id: 'c', label: 'Checks' }]} />
        <TabPanel id={tab}>Panel for tab “{tab}”.</TabPanel>
      </Card>
      <Card className="space-y-2"><h2 className="font-semibold">Loading, empty, error</h2>
        <Skeleton className="h-6 w-1/2" /><Skeleton className="h-6 w-2/3" />
        <EmptyState title="No defects selected">Pick a profile or add a defect rule to see anomalies.</EmptyState>
        <ErrorState error={new ApiError('network', 'Failed to fetch')} onRetry={() => toast.push({ tone: 'info', text: 'Retrying…' })} />
      </Card>
      <Dialog open={open} onClose={() => setOpen(false)} title="Discard changes?" footer={<><Button onClick={() => setOpen(false)}>Cancel</Button><Button variant="danger" onClick={() => setOpen(false)}>Discard</Button></>}>Your scenario edits will be lost.</Dialog>
    </div>
  );
}

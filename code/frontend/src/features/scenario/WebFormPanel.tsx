import { PanelCard } from '@/app/StepFrame';
import { Select } from '@/components/ui';
import type { Scenario, WebFormSetting } from '@/lib/api';

const PAIRS: { id: WebFormSetting; label: string }[] = [
  { id: 'auto', label: 'Automatic (follows the profile)' }, { id: 'off', label: 'Off' },
  { id: 'within_budget', label: 'Within the quality mix' }, { id: 'all', label: 'Every limit' },
];
const INPUTS: { id: WebFormSetting; label: string }[] = [
  { id: 'auto', label: 'Off (default)' }, { id: 'within_budget', label: 'Within the quality mix' }, { id: 'all', label: 'Every style on every field' },
];

/** Web form tests: boundary pairs (a value on each limit and one just outside it) and the ways people really mistype. */
export function WebFormPanel({ scenario, onChange }: { scenario: Scenario; onChange: (patch: Partial<Scenario>) => void }) {
  return (
    <PanelCard title="Web form tests">
      <div className="grid gap-3 sm:grid-cols-2">
        <Select label="Boundary pairs" value={scenario.boundaryPairs ?? 'auto'} onChange={(e) => onChange({ boundaryPairs: e.target.value as WebFormSetting })}
          hint="For each limit of the form, one value that sits on it (accepted) and one just outside it (rejected).">
          {PAIRS.map((o) => <option key={o.id} value={o.id}>{o.label}</option>)}
        </Select>
        <Select label="Form-style bad inputs" value={scenario.badInputs ?? 'auto'} onChange={(e) => onChange({ badInputs: e.target.value as WebFormSetting })}
          hint="Typical mistakes: an email without @, a wrong-case or padded choice, markup or digits in a name, a link without https.">
          {INPUTS.map((o) => <option key={o.id} value={o.id}>{o.label}</option>)}
        </Select>
      </div>
      <p className="mt-2 text-xs text-muted">"Within the quality mix" keeps to the percentages above; "Every limit" and "Every style" add rows whatever the percentages say.</p>
    </PanelCard>
  );
}

import { StepFrame } from '@/app/StepFrame';
import { EmptyState } from '@/components/feedback';
import { api } from '@/lib/api';
import { useDraft } from '@/state/draft';
import { ApiReplay } from './ApiReplay';
import { DatabaseDelivery } from './DatabaseDelivery';
import { PipelineDelivery } from './PipelineDelivery';

/** Step 9, Deliver: send the run where its user would use it. What that means depends on the mode. */
export function LoadPage() {
  const { draft } = useDraft();
  return (
    <StepFrame id="load" hideNext>
      {api.source === 'fixture'
        ? <EmptyState title="Delivering needs the backend">The demo mode replays the organisers' sample packs, so there is no real run to deliver. Start the SynthForge server and run the journey in live mode.</EmptyState>
        : draft.mode === 'pipeline' ? <PipelineDelivery />
        : draft.mode === 'api' ? <ApiReplay />
        : <DatabaseDelivery />}
    </StepFrame>
  );
}

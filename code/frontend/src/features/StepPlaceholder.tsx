import { StepFrame } from '@/app/StepFrame';
import { Card } from '@/components/ui';
import type { StepId } from '@/lib/journey';

/** Temporary page body used until the step's checkpoint lands. */
export function StepPlaceholder({ id, checkpoint }: { id: StepId; checkpoint: string }) {
  return (
    <StepFrame id={id}>
      <Card><p className="text-muted">This step is built in {checkpoint}.</p></Card>
    </StepFrame>
  );
}

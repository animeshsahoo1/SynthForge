import { useMutation } from '@tanstack/react-query';
import { Button, Card, useToast } from '@/components/ui';
import { api, type ModeId } from '@/lib/api';
import { toApiError } from '@/lib/api/errors';
import { adaptScenario } from '@/state/useScenario';
import { useDraft } from '@/state/draft';

const TOTAL: Record<ModeId, string> = {
  etl: 'about 38,000 rows over 6 tables', pipeline: '24 hourly batches, 12,000 events', api: '2,000 valid requests plus 20 of each defect', form: '20,000 sign-ups',
};

/** Loads the mode's bundled schema together with its large-volume scenario, to test the application at scale. */
export function LargeSample({ mode }: { mode: ModeId }) {
  const { dispatch } = useDraft();
  const toast = useToast();
  const load = useMutation({
    mutationFn: async () => ({ schema: await api.getSampleSchema(mode), scenario: await api.getDefaultScenario(mode, 'big') }),
    onSuccess: ({ schema, scenario }) => {
      dispatch({ type: 'setSchema', schema, source: { kind: 'sample', name: `${schema.title ?? schema.schema_id} (large)` } });
      dispatch({ type: 'setScenario', scenario: adaptScenario(scenario, schema) });
      toast.push({ tone: 'success', text: `Loaded the large sample: ${TOTAL[mode]}. Continue to check it, then generate.` });
    },
    onError: (e) => toast.push({ tone: 'error', text: toApiError(e).message }),
  });
  return (
    <Card className="flex flex-wrap items-center justify-between gap-3">
      <div className="min-w-0">
        <h2 className="font-semibold">Test at a large volume</h2>
        <p className="text-[13px] text-muted">Loads the bundled schema with a big scenario ({TOTAL[mode]}). A run can take a minute or two.</p>
      </div>
      <Button loading={load.isPending} onClick={() => load.mutate()}>Load the large sample</Button>
    </Card>
  );
}

import { useEffect } from 'react';
import { useQuery } from '@tanstack/react-query';
import { api, type Scenario } from '@/lib/api';
import type { CanonicalSchema } from '@/lib/types';
import { useDraft } from './draft';

/** Default scenario values keyed to the entities of the user's schema (unknown entities get 100 rows). */
export function adaptScenario(sc: Scenario, schema: CanonicalSchema): Scenario {
  const volume: Record<string, number> = {};
  for (const e of schema.entities) volume[e.name] = sc.volume[e.name] ?? 100;
  return { ...sc, volume };
}

/** Makes sure draft.scenario exists (seeded from the mode's defaults) and returns it. */
export function useEnsureScenario() {
  const { draft, dispatch } = useDraft();
  const defaults = useQuery({ queryKey: ['default-scenario', draft.mode], queryFn: () => api.getDefaultScenario(draft.mode!), enabled: !!draft.mode && !draft.scenario });
  useEffect(() => {
    if (!draft.scenario && defaults.data && draft.schema) dispatch({ type: 'setScenario', scenario: adaptScenario(defaults.data, draft.schema) });
  }, [draft.scenario, defaults.data, draft.schema, dispatch]);
  return { scenario: draft.scenario, isLoading: !draft.scenario && defaults.isPending, error: defaults.error, retry: () => defaults.refetch() };
}

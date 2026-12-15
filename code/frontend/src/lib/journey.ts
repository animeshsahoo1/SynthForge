/** The journey: eight steps fixed by the team, plus step 9 (Load) to put the generated tables into a database. */
export type StepId =
  | 'start' | 'schema' | 'clean-preview' | 'scenario'
  | 'defect-preview' | 'generate' | 'results' | 'validate' | 'load';

export interface Step {
  id: StepId;
  n: number;
  label: string;
  path: string;
  summary: string;
}

export const STEPS: readonly Step[] = [
  { id: 'start', n: 1, label: 'Start', path: '/start', summary: 'Select generation mode' },
  { id: 'schema', n: 2, label: 'Schema', path: '/schema', summary: 'Upload or design the schema' },
  { id: 'clean-preview', n: 3, label: 'Clean Preview', path: '/clean-preview', summary: 'Sample of valid records' },
  { id: 'scenario', n: 4, label: 'Scenario', path: '/scenario', summary: 'Volume, seed, profile, defects' },
  { id: 'defect-preview', n: 5, label: 'Defect Preview', path: '/defect-preview', summary: 'Records with injected anomalies' },
  { id: 'generate', n: 6, label: 'Generate', path: '/generate', summary: 'Generation progress' },
  { id: 'results', n: 7, label: 'Results', path: '/results', summary: 'Data, metrics, downloads' },
  { id: 'validate', n: 8, label: 'Validate', path: '/validate', summary: 'Quality report and validation' },
  { id: 'load', n: 9, label: 'Deliver', path: '/deliver', summary: 'Send the data where it is used' },
] as const;

export interface FeedbackEdge { from: StepId; to: StepId; label: string }

/** Backward "feedback" navigation that the UI must offer. */
export const FEEDBACK_EDGES: readonly FeedbackEdge[] = [
  { from: 'clean-preview', to: 'schema', label: 'Fix the schema' },
  { from: 'defect-preview', to: 'scenario', label: 'Change the scenario' },
  { from: 'validate', to: 'scenario', label: 'Rerun with a new scenario' },
] as const;

export const stepById = (id: StepId): Step => STEPS.find((s) => s.id === id)!;
export const stepByPath = (path: string): Step | undefined => STEPS.find((s) => path.startsWith(s.path));
export const feedbackFrom = (id: StepId): FeedbackEdge[] => FEEDBACK_EDGES.filter((e) => e.from === id);

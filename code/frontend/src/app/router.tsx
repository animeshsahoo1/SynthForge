import { createHashRouter, createMemoryRouter, type RouteObject } from 'react-router-dom';
import { IndexRedirect, NotFound, Shell, StepGuard } from './Shell';
import { StartPage } from '@/features/StartPage';
import { SchemaPage } from '@/features/schema/SchemaPage';
import { CleanPreviewPage } from '@/features/clean/CleanPreviewPage';
import { ScenarioPage } from '@/features/scenario/ScenarioPage';
import { DefectPreviewPage } from '@/features/defects/DefectPreviewPage';
import { GeneratePage } from '@/features/generate/GeneratePage';
import { ResultsPage } from '@/features/results/ResultsPage';
import { ValidatePage } from '@/features/validate/ValidatePage';
import { LoadPage } from '@/features/load/LoadPage';
import { Foundation } from '@/features/Foundation';
import { AboutPage } from '@/features/AboutPage';

const g = (id: Parameters<typeof StepGuard>[0]['id'], el: React.ReactNode) => <StepGuard id={id}>{el}</StepGuard>;

export const appRoutes: RouteObject[] = [
  {
    element: <Shell />,
    children: [
      { path: '/', element: <IndexRedirect /> },
      { path: '/start', element: g('start', <StartPage />) },
      { path: '/schema', element: g('schema', <SchemaPage />) },
      { path: '/clean-preview', element: g('clean-preview', <CleanPreviewPage />) },
      { path: '/scenario', element: g('scenario', <ScenarioPage />) },
      { path: '/defect-preview', element: g('defect-preview', <DefectPreviewPage />) },
      { path: '/generate', element: g('generate', <GeneratePage />) },
      { path: '/results', element: g('results', <ResultsPage />) },
      { path: '/validate', element: g('validate', <ValidatePage />) },
      { path: '/deliver', element: g('load', <LoadPage />) },
      { path: '/about', element: <AboutPage /> },
      { path: '/foundation', element: <Foundation /> },
      { path: '*', element: <NotFound /> },
    ],
  },
];

// Hash router: deep links work when FastAPI serves a static index.html (decision D4).
export const router = createHashRouter(appRoutes);
export const createTestRouter = (path: string) => createMemoryRouter(appRoutes, { initialEntries: [path] });

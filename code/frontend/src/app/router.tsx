import { createHashRouter } from 'react-router-dom';
import { Foundation } from '@/features/Foundation';

// Hash router: deep links work when FastAPI serves a static index.html (decision D4).
export const router = createHashRouter([
  { path: '/', element: <Foundation /> },
  { path: '/foundation', element: <Foundation /> },
]);

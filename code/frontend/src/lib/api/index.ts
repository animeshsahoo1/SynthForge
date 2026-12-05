import { fixtureApi } from './fixtureApi';
import { liveApi } from './liveApi';
import type { SynthForgeApi } from './contract';

/** VITE_API_MODE=live switches every screen to the backend; default is the temporary fixtures. */
export const api: SynthForgeApi = import.meta.env.VITE_API_MODE === 'live' ? liveApi : fixtureApi;
export * from './contract';
export { ApiError, toApiError } from './errors';

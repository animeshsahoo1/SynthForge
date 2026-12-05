import { fixtureApi } from './fixtureApi';
import { liveApi } from './liveApi';
import { apiConfig } from './config';
import type { SynthForgeApi } from './contract';

/** VITE_API_MODE=live switches every screen to the backend; default is the temporary fixtures. */
export const api: SynthForgeApi = apiConfig.mode === 'live' ? liveApi : fixtureApi;
export * from './contract';
export { ApiError, toApiError } from './errors';
export { apiConfig } from './config';
export { liveApi, routes } from './liveApi';
export { fixtureApi } from './fixtureApi';

/** Runtime configuration for the API layer. Set in .env.local or the shell (see HANDOVER.md). */
export const apiConfig = {
  /** 'fixture' (default, organizer sample data) or 'live' (HTTP backend). */
  mode: (import.meta.env.VITE_API_MODE === 'live' ? 'live' : 'fixture') as 'fixture' | 'live',
  /** Base URL of the backend API. Same-origin '/api' by default (Vite proxies it in dev). */
  baseUrl: ((import.meta.env.VITE_API_BASE_URL as string | undefined) ?? '/api').replace(/\/+$/, ''),
  /** Per-request timeout in milliseconds. */
  timeoutMs: Number(import.meta.env.VITE_API_TIMEOUT_MS ?? 30000) || 30000,
};

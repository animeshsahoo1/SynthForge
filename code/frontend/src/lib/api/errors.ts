export type ApiErrorKind = 'network' | 'server' | 'validation' | 'privacy' | 'not-found' | 'unknown';

/** Single error type for the whole service layer. Mirrors the proposed {error:{code,message,details}} envelope. */
export class ApiError extends Error {
  readonly kind: ApiErrorKind;
  readonly code: string;
  readonly details?: unknown;
  constructor(kind: ApiErrorKind, message: string, code: string = kind, details?: unknown) {
    super(message);
    this.name = 'ApiError';
    this.kind = kind;
    this.code = code;
    this.details = details;
  }
}

export const toApiError = (e: unknown): ApiError =>
  e instanceof ApiError ? e : new ApiError('unknown', e instanceof Error ? e.message : 'Unexpected error');

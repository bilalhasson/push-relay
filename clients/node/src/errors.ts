/** Errors thrown by the Push Relay client. */

export interface ErrorContext {
  status?: number;
  response?: Response;
}

/** Base error for any failed Push Relay request. */
export class PushRelayError extends Error {
  readonly status?: number;
  readonly response?: Response;

  constructor(message: string, ctx: ErrorContext = {}) {
    super(message);
    this.name = "PushRelayError";
    this.status = ctx.status;
    this.response = ctx.response;
  }
}

/** 401 — the send key was missing, wrong, or expired. */
export class PushRelayAuthError extends PushRelayError {
  constructor(message: string, ctx: ErrorContext = {}) {
    super(message, ctx);
    this.name = "PushRelayAuthError";
  }
}

/** 400 — the request body was rejected (carries the server's message). */
export class PushRelayValidationError extends PushRelayError {
  constructor(message: string, ctx: ErrorContext = {}) {
    super(message, ctx);
    this.name = "PushRelayValidationError";
  }
}

export class PushRelayError extends Error {
  readonly status?: number;
  constructor(message: string, status?: number) {
    super(message);
    this.name = "PushRelayError";
    this.status = status;
  }
}

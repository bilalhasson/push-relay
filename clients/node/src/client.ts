import { PushRelayAuthError, PushRelayError, PushRelayValidationError } from "./errors.js";
import type { NotificationInput, SendResult } from "./models.js";

const BACKOFF_MS = 250;

export interface PushRelayOptions {
  /** Per-request timeout in ms (default 10000). */
  timeoutMs?: number;
  /** Retries on network error / 5xx, with backoff (default 2). */
  retries?: number;
  /** Inject a fetch implementation (defaults to global fetch). Useful for testing. */
  fetch?: typeof fetch;
}

export interface SendOptions {
  /** Seconds the push service should retry delivery (transport TTL). */
  ttl?: number;
  urgency?: "very-low" | "low" | "normal" | "high";
  /** Deliver at this time instead of now. Mutually exclusive with delaySeconds. */
  sendAt?: Date | string;
  /** Deliver this many seconds from now. Mutually exclusive with sendAt. */
  delaySeconds?: number;
}

/**
 * Client for the Push Relay send API.
 *
 * ```ts
 * const pr = new PushRelay("https://push-relay.demo.bilalhasson.com", "prk_…");
 * await pr.send("alerts", { title: "Site down", body: "api is not responding" }, { urgency: "high" });
 * ```
 */
export class PushRelay {
  readonly baseUrl: string;
  readonly key?: string;
  private readonly timeoutMs: number;
  private readonly retries: number;
  private readonly fetchImpl: typeof fetch;

  constructor(baseUrl: string, key?: string, opts: PushRelayOptions = {}) {
    if (!baseUrl) throw new Error("baseUrl is required");
    this.baseUrl = baseUrl.replace(/\/+$/, "");
    this.key = key;
    this.timeoutMs = opts.timeoutMs ?? 10_000;
    this.retries = opts.retries ?? 2;
    const impl = opts.fetch ?? globalThis.fetch;
    if (!impl) throw new Error("global fetch is unavailable (Node < 18?); pass opts.fetch");
    this.fetchImpl = impl;
  }

  /** Send (or schedule) a notification to every subscription for `label`. */
  async send(
    label: string,
    notification: NotificationInput,
    opts: SendOptions = {},
  ): Promise<SendResult> {
    if (!this.key) throw new Error("A send key is required to send (set it on the client).");
    if (!notification || !notification.title) throw new Error("notification.title is required.");
    if (opts.sendAt != null && opts.delaySeconds != null) {
      throw new Error("Provide only one of sendAt / delaySeconds.");
    }

    const payload: Record<string, unknown> = { label, notification };
    if (opts.ttl != null) payload.ttl = opts.ttl;
    if (opts.urgency != null) payload.urgency = opts.urgency;
    if (opts.sendAt != null) {
      payload.send_at = opts.sendAt instanceof Date ? opts.sendAt.toISOString() : opts.sendAt;
    }
    if (opts.delaySeconds != null) payload.delay_seconds = opts.delaySeconds;

    const data = (await this.request("/api/v1/send", payload, true)) as Record<string, unknown>;
    return {
      sent: data.sent as number | undefined,
      removed: data.removed as number | undefined,
      failed: data.failed as number | undefined,
      scheduled: Boolean(data.scheduled),
      raw: data ?? {},
    };
  }

  /** Mint a self-serve demo key (no auth). Returns `{ key, prefix, label, expires_at }`. */
  static async generateKey(
    baseUrl: string,
    opts: PushRelayOptions = {},
  ): Promise<Record<string, unknown>> {
    const client = new PushRelay(baseUrl, undefined, opts);
    return (await client.request("/api/v1/keys", null, false)) as Record<string, unknown>;
  }

  private async request(path: string, json: unknown, auth: boolean): Promise<unknown> {
    const url = this.baseUrl + path;
    const headers: Record<string, string> = { Accept: "application/json" };
    if (auth && this.key) headers.Authorization = `Bearer ${this.key}`;
    const init: RequestInit = { method: "POST", headers };
    if (json != null) {
      headers["Content-Type"] = "application/json";
      init.body = JSON.stringify(json);
    }

    let lastErr: unknown;
    for (let attempt = 0; attempt <= this.retries; attempt++) {
      const controller = new AbortController();
      const timer = setTimeout(() => controller.abort(), this.timeoutMs);
      let res: Response;
      try {
        res = await this.fetchImpl(url, { ...init, signal: controller.signal });
      } catch (err) {
        lastErr = err;
        if (attempt < this.retries) {
          await sleep(BACKOFF_MS * (attempt + 1));
          continue;
        }
        throw new PushRelayError(`request to ${url} failed: ${String(err)}`);
      } finally {
        clearTimeout(timer);
      }

      if (res.status >= 500 && attempt < this.retries) {
        await sleep(BACKOFF_MS * (attempt + 1));
        continue;
      }
      return parse(res);
    }
    throw new PushRelayError(`request to ${url} failed: ${String(lastErr)}`);
  }
}

function sleep(ms: number): Promise<void> {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

async function parse(res: Response): Promise<unknown> {
  let data: unknown = {};
  const text = await res.text();
  if (text) {
    try {
      data = JSON.parse(text);
    } catch {
      data = {};
    }
  }
  if (res.ok) return data;

  const obj = typeof data === "object" && data !== null ? (data as Record<string, unknown>) : {};
  const message =
    (obj.detail as string) ||
    Object.entries(obj)
      .map(([k, v]) => `${k}: ${v}`)
      .join("; ") ||
    res.statusText ||
    `HTTP ${res.status}`;

  if (res.status === 401) throw new PushRelayAuthError(message, { status: res.status, response: res });
  if (res.status === 400) {
    throw new PushRelayValidationError(message, { status: res.status, response: res });
  }
  throw new PushRelayError(`HTTP ${res.status}: ${message}`, { status: res.status, response: res });
}

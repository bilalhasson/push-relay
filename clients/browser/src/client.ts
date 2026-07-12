import { PushRelayError } from "./errors.js";

export interface PushRelayClientOptions {
  /** Push Relay deployment base URL, e.g. https://push-relay.demo.bilalhasson.com */
  baseUrl: string;
  /** Mode A (browser-direct): the app's publishable key (`ppk_…`). Registers straight to Push Relay
   *  (requires the app's origin to be allow-listed on Push Relay for CORS). */
  publishableKey?: string;
  /** Mode B (backend-proxied): your own endpoint that relays the subscription to Push Relay. */
  registerUrl?: string;
  /** VAPID public key (applicationServerKey). If omitted, fetched from Push Relay. */
  vapidPublicKey?: string;
  /** Same-origin Service Worker URL the app serves (default "/sw.js"). */
  serviceWorkerUrl?: string;
  /** Optional Service Worker scope. */
  serviceWorkerScope?: string;
  /** Inject a fetch implementation (testing). */
  fetch?: typeof fetch;
}

/**
 * Subscribe a browser to Push Relay: register the Service Worker, request permission, subscribe to
 * the Push API, and register the subscription — either straight to Push Relay with a publishable
 * key (mode A) or to your own backend (mode B).
 */
export class PushRelayClient {
  private readonly baseUrl: string;
  private readonly publishableKey?: string;
  private readonly registerUrl?: string;
  private readonly vapidPublicKey?: string;
  private readonly swUrl: string;
  private readonly swScope?: string;
  private readonly fetchImpl: typeof fetch;

  constructor(opts: PushRelayClientOptions) {
    if (!opts.baseUrl) throw new Error("baseUrl is required");
    if (!opts.publishableKey && !opts.registerUrl) {
      throw new Error("Provide publishableKey (mode A) or registerUrl (mode B).");
    }
    this.baseUrl = opts.baseUrl.replace(/\/+$/, "");
    this.publishableKey = opts.publishableKey;
    this.registerUrl = opts.registerUrl;
    this.vapidPublicKey = opts.vapidPublicKey;
    this.swUrl = opts.serviceWorkerUrl ?? "/sw.js";
    this.swScope = opts.serviceWorkerScope;
    // Bind to globalThis: a bare/detached `fetch` reference called as `this.fetchImpl(...)` runs
    // with the wrong receiver, which browsers reject with "Illegal invocation".
    this.fetchImpl = opts.fetch ?? globalThis.fetch.bind(globalThis);
  }

  /** True if this browser supports Web Push. */
  isSupported(): boolean {
    return (
      typeof navigator !== "undefined" &&
      "serviceWorker" in navigator &&
      typeof PushManager !== "undefined" &&
      typeof Notification !== "undefined"
    );
  }

  /** True if this browser already has a Push subscription. */
  async isSubscribed(): Promise<boolean> {
    if (!this.isSupported()) return false;
    const reg = await navigator.serviceWorker.ready;
    return Boolean(await reg.pushManager.getSubscription());
  }

  /** Register the SW, request permission, subscribe, and register the subscription. */
  async subscribe(label: string): Promise<PushSubscriptionJSON> {
    if (!label) throw new Error("label is required");
    if (!this.isSupported()) {
      throw new PushRelayError("Web Push is not supported in this browser.");
    }

    await navigator.serviceWorker.register(
      this.swUrl,
      this.swScope ? { scope: this.swScope } : undefined,
    );

    const permission = await Notification.requestPermission();
    if (permission !== "granted") {
      throw new PushRelayError(`Notification permission was not granted (${permission}).`);
    }

    const reg = await navigator.serviceWorker.ready;
    let sub = await reg.pushManager.getSubscription();
    if (!sub) {
      const vapid = this.vapidPublicKey ?? (await this.fetchVapidKey());
      sub = await reg.pushManager.subscribe({
        userVisibleOnly: true,
        applicationServerKey: urlBase64ToUint8Array(vapid) as BufferSource,
      });
    }

    const json = sub.toJSON();
    await this.register(label, json);
    return json;
  }

  /** Unsubscribe this browser and (mode A) tell Push Relay to drop the endpoint. */
  async unsubscribe(): Promise<void> {
    if (!this.isSupported()) return;
    const reg = await navigator.serviceWorker.ready;
    const sub = await reg.pushManager.getSubscription();
    if (!sub) return;
    const { endpoint } = sub;
    await sub.unsubscribe();
    if (this.publishableKey) {
      try {
        await this.fetchImpl(
          `${this.baseUrl}/api/v1/subscriptions?endpoint=${encodeURIComponent(endpoint)}`,
          { method: "DELETE" },
        );
      } catch {
        /* best-effort; Push Relay also prunes dead endpoints on the next send (410/404) */
      }
    }
  }

  private async register(label: string, subscription: PushSubscriptionJSON): Promise<void> {
    if (this.publishableKey) {
      // Mode A — straight to Push Relay with the publishable key.
      await this.postJson(`${this.baseUrl}/api/v1/subscriptions`, {
        label,
        key: this.publishableKey,
        subscription,
      });
    } else {
      // Mode B — your backend relays it to Push Relay.
      await this.postJson(this.registerUrl as string, { label, subscription });
    }
  }

  private async fetchVapidKey(): Promise<string> {
    const res = await this.fetchImpl(`${this.baseUrl}/api/v1/vapid-public-key`);
    if (!res.ok) throw new PushRelayError("Could not fetch the VAPID public key.", res.status);
    return (await res.json()).publicKey as string;
  }

  private async postJson(url: string, body: unknown): Promise<void> {
    const res = await this.fetchImpl(url, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    if (!res.ok) {
      throw new PushRelayError(`Registration failed (HTTP ${res.status}).`, res.status);
    }
  }
}

/** base64url → Uint8Array (the applicationServerKey format). */
export function urlBase64ToUint8Array(base64: string): Uint8Array {
  const padding = "=".repeat((4 - (base64.length % 4)) % 4);
  const b64 = (base64 + padding).replace(/-/g, "+").replace(/_/g, "/");
  const raw = atob(b64);
  const out = new Uint8Array(raw.length);
  for (let i = 0; i < raw.length; i++) out[i] = raw.charCodeAt(i);
  return out;
}

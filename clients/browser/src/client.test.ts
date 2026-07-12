import { afterEach, describe, expect, it, vi } from "vitest";

import { PushRelayClient, urlBase64ToUint8Array } from "./index.js";

function installBrowserStubs(existingSub: unknown = null) {
  const sub = {
    endpoint: "https://push.example/x",
    toJSON: () => ({ endpoint: "https://push.example/x", keys: { p256dh: "p", auth: "a" } }),
    unsubscribe: async () => true,
  };
  const pushManager = {
    getSubscription: async () => existingSub,
    subscribe: async () => sub,
  };
  const reg = { pushManager };
  vi.stubGlobal("navigator", {
    serviceWorker: { register: async () => reg, ready: Promise.resolve(reg) },
  });
  vi.stubGlobal("Notification", { requestPermission: async () => "granted", permission: "granted" });
  vi.stubGlobal("PushManager", function PushManager() {});
  return { sub, reg };
}

function recordingFetch() {
  const calls: Array<{ url: string; init?: RequestInit }> = [];
  const impl = (async (url: string, init?: RequestInit) => {
    calls.push({ url, init });
    return { ok: true, status: 201, json: async () => ({}) } as Response;
  }) as unknown as typeof fetch;
  return { impl, calls };
}

afterEach(() => vi.unstubAllGlobals());

describe("PushRelayClient", () => {
  it("requires a mode (publishableKey or registerUrl)", () => {
    expect(() => new PushRelayClient({ baseUrl: "https://relay.test" })).toThrow(/mode/);
  });

  it("mode A: registers straight to Push Relay with the publishable key", async () => {
    installBrowserStubs();
    const { impl, calls } = recordingFetch();
    const client = new PushRelayClient({
      baseUrl: "https://relay.test/",
      publishableKey: "ppk_x",
      vapidPublicKey: "AAAA",
      fetch: impl,
    });
    const json = await client.subscribe("u1");
    expect(json.endpoint).toBe("https://push.example/x");
    expect(calls).toHaveLength(1); // vapidPublicKey provided → no key fetch, just register
    expect(calls[0].url).toBe("https://relay.test/api/v1/subscriptions");
    const body = JSON.parse(calls[0].init!.body as string);
    expect(body).toEqual({
      label: "u1",
      key: "ppk_x",
      subscription: { endpoint: "https://push.example/x", keys: { p256dh: "p", auth: "a" } },
    });
  });

  it("mode B: posts the subscription to your backend (no key)", async () => {
    installBrowserStubs();
    const { impl, calls } = recordingFetch();
    const client = new PushRelayClient({
      baseUrl: "https://relay.test",
      registerUrl: "/api/push/subscribe",
      vapidPublicKey: "AAAA",
      fetch: impl,
    });
    await client.subscribe("u1");
    expect(calls[0].url).toBe("/api/push/subscribe");
    const body = JSON.parse(calls[0].init!.body as string);
    expect(body.key).toBeUndefined();
    expect(body).toMatchObject({ label: "u1" });
  });

  it("fetches the VAPID key when not provided", async () => {
    installBrowserStubs();
    const calls: string[] = [];
    const impl = (async (url: string) => {
      calls.push(url);
      return { ok: true, status: 200, json: async () => ({ publicKey: "AAAA" }) } as Response;
    }) as unknown as typeof fetch;
    const client = new PushRelayClient({
      baseUrl: "https://relay.test",
      publishableKey: "ppk_x",
      fetch: impl,
    });
    await client.subscribe("u1");
    expect(calls).toContain("https://relay.test/api/v1/vapid-public-key");
  });

  it("binds global fetch so it isn't called with the wrong receiver", async () => {
    installBrowserStubs();
    const seen: string[] = [];
    // Mimics the browser: native fetch throws "Illegal invocation" unless `this` is globalThis.
    const strictFetch = function (this: unknown, url: string) {
      if (this !== globalThis) throw new TypeError("Illegal invocation");
      seen.push(url);
      return { ok: true, status: 200, json: async () => ({ publicKey: "AAAA" }) } as Response;
    };
    vi.stubGlobal("fetch", strictFetch);
    const client = new PushRelayClient({ baseUrl: "https://relay.test", publishableKey: "ppk_x" });
    await client.subscribe("u1"); // uses global fetch for the VAPID key + register
    expect(seen.length).toBeGreaterThan(0);
  });

  it("throws without a label", async () => {
    installBrowserStubs();
    const { impl } = recordingFetch();
    const client = new PushRelayClient({ baseUrl: "x", publishableKey: "ppk_x", fetch: impl });
    await expect(client.subscribe("")).rejects.toThrow(/label/);
  });
});

describe("urlBase64ToUint8Array", () => {
  it("decodes base64url to bytes", () => {
    const out = urlBase64ToUint8Array("AAAA");
    expect(out).toBeInstanceOf(Uint8Array);
    expect(Array.from(out)).toEqual([0, 0, 0]);
  });
});

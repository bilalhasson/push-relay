import { describe, expect, it } from "vitest";

import {
  PushRelay,
  PushRelayAuthError,
  PushRelayError,
  PushRelayValidationError,
} from "./index.js";

interface StubResponse {
  status: number;
  body?: unknown;
  statusText?: string;
}

function stub(...responses: StubResponse[]) {
  const calls: Array<{ url: string; init: RequestInit }> = [];
  const fetchImpl = (async (url: string, init: RequestInit) => {
    calls.push({ url, init });
    const r = responses.shift();
    if (!r) throw new Error("no stubbed response left");
    const text = r.body === undefined ? "" : JSON.stringify(r.body);
    return {
      status: r.status,
      ok: r.status >= 200 && r.status < 300,
      statusText: r.statusText ?? "",
      text: async () => text,
    } as Response;
  }) as unknown as typeof fetch;
  return { fetchImpl, calls };
}

function make(...responses: StubResponse[]) {
  const { fetchImpl, calls } = stub(...responses);
  const pr = new PushRelay("https://relay.test/", "prk_test", { fetch: fetchImpl, retries: 0 });
  return { pr, calls };
}

function bodyOf(init: RequestInit): Record<string, unknown> {
  return JSON.parse(init.body as string);
}
function headersOf(init: RequestInit): Record<string, string> {
  return init.headers as Record<string, string>;
}

describe("PushRelay.send", () => {
  it("builds the payload, sets auth, parses counts", async () => {
    const { pr, calls } = make({ status: 202, body: { sent: 2, removed: 1, failed: 0 } });
    const res = await pr.send(
      "alerts",
      { title: "Hi", body: "b", url: "/u", actionUrls: { open: "/o" }, badgeCount: 5 },
      { ttl: 60, urgency: "high" },
    );
    const { url, init } = calls[0];
    expect(url).toBe("https://relay.test/api/v1/send");
    expect(headersOf(init).Authorization).toBe("Bearer prk_test");
    expect(headersOf(init)["Content-Type"]).toBe("application/json");
    const body = bodyOf(init);
    expect(body.label).toBe("alerts");
    expect((body.notification as Record<string, unknown>).title).toBe("Hi");
    expect((body.notification as Record<string, unknown>).actionUrls).toEqual({ open: "/o" });
    expect((body.notification as Record<string, unknown>).badgeCount).toBe(5);
    expect(body.ttl).toBe(60);
    expect(body.urgency).toBe("high");
    expect(res).toMatchObject({ sent: 2, removed: 1, failed: 0, scheduled: false });
  });

  it("schedules with delaySeconds", async () => {
    const { pr, calls } = make({ status: 202, body: { scheduled: true } });
    const res = await pr.send("alerts", { title: "x" }, { delaySeconds: 300 });
    expect(bodyOf(calls[0].init).delay_seconds).toBe(300);
    expect(res.scheduled).toBe(true);
  });

  it("serializes a Date sendAt to ISO", async () => {
    const { pr, calls } = make({ status: 202, body: { scheduled: true } });
    await pr.send("alerts", { title: "x" }, { sendAt: new Date("2026-07-11T09:00:00Z") });
    expect(bodyOf(calls[0].init).send_at).toBe("2026-07-11T09:00:00.000Z");
  });

  it("requires a title", async () => {
    const { pr } = make();
    await expect(pr.send("alerts", { title: "" })).rejects.toThrow(/title/);
  });

  it("requires a key", async () => {
    const pr = new PushRelay("https://relay.test", undefined, { fetch: stub().fetchImpl });
    await expect(pr.send("alerts", { title: "x" })).rejects.toThrow(/key/);
  });

  it("rejects both schedule fields", async () => {
    const { pr } = make();
    await expect(
      pr.send("alerts", { title: "x" }, { sendAt: "2026-01-01T00:00:00Z", delaySeconds: 5 }),
    ).rejects.toThrow(/only one/);
  });

  it("maps 401 to PushRelayAuthError", async () => {
    const { pr } = make({ status: 401, body: { detail: "Invalid or expired API key." } });
    await expect(pr.send("alerts", { title: "x" })).rejects.toBeInstanceOf(PushRelayAuthError);
  });

  it("maps 400 to PushRelayValidationError with message", async () => {
    const { pr } = make({ status: 400, body: { detail: "notification.title is required." } });
    await expect(pr.send("alerts", { title: "x" })).rejects.toThrow(/title/);
    const { pr: pr2 } = make({ status: 400, body: { detail: "bad" } });
    await expect(pr2.send("alerts", { title: "x" })).rejects.toBeInstanceOf(
      PushRelayValidationError,
    );
  });

  it("retries a transient 500 then succeeds", async () => {
    const { fetchImpl, calls } = stub(
      { status: 500, body: {} },
      { status: 202, body: { sent: 1 } },
    );
    const pr = new PushRelay("https://relay.test", "prk_test", { fetch: fetchImpl, retries: 2 });
    const res = await pr.send("alerts", { title: "x" });
    expect(res.sent).toBe(1);
    expect(calls.length).toBe(2);
  });

  it("raises PushRelayError after retries are exhausted", async () => {
    const { pr } = make({ status: 500, body: { detail: "boom" } });
    await expect(pr.send("alerts", { title: "x" })).rejects.toBeInstanceOf(PushRelayError);
  });
});

describe("PushRelay.generateKey", () => {
  it("needs no auth", async () => {
    const { fetchImpl, calls } = stub({
      status: 201,
      body: { key: "prk_abc", prefix: "prk_abc123", label: "demo-x", expires_at: "2026-07-11" },
    });
    const data = await PushRelay.generateKey("https://relay.test", { fetch: fetchImpl });
    expect(data.key).toBe("prk_abc");
    expect(calls[0].url).toBe("https://relay.test/api/v1/keys");
    expect((calls[0].init.headers as Record<string, string>).Authorization).toBeUndefined();
  });
});

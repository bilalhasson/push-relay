import { useEffect, useState } from "react";
import { PushRelayClient } from "@bilalhasson/push-relay-browser";

// Mode A (browser-direct): the demo subscribes straight to Push Relay with the app's *publishable*
// key. Push Relay must allow this origin (set via `create_app --origin http://localhost:5173`).
const client = new PushRelayClient({
  baseUrl: import.meta.env.VITE_PUSHRELAY_BASE_URL,
  publishableKey: import.meta.env.VITE_PUSHRELAY_PUBLISHABLE_KEY,
  serviceWorkerUrl: "/sw.js",
});

// This browser subscribes under a label; the send-server targets the same label.
const LABEL = "demo-user";

export function App() {
  const [subscribed, setSubscribed] = useState(false);
  const [busy, setBusy] = useState(false);
  const [log, setLog] = useState<string[]>([]);

  const say = (m: string) => setLog((prev) => [`${new Date().toLocaleTimeString()}  ${m}`, ...prev]);

  useEffect(() => {
    client.isSubscribed().then(setSubscribed).catch(() => {});
  }, []);

  async function subscribe() {
    setBusy(true);
    try {
      const sub = await client.subscribe(LABEL);
      setSubscribed(true);
      say(`Subscribed as "${LABEL}" → ${new URL(sub.endpoint!).host}`);
    } catch (e) {
      say(`Subscribe failed: ${(e as Error).message}`);
    } finally {
      setBusy(false);
    }
  }

  async function unsubscribe() {
    setBusy(true);
    try {
      await client.unsubscribe();
      setSubscribed(false);
      say("Unsubscribed.");
    } finally {
      setBusy(false);
    }
  }

  async function sendTest() {
    setBusy(true);
    try {
      const res = await fetch("/api/send", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          label: LABEL,
          title: "Hello from the React demo",
          body: "This came through Push Relay via the SDKs.",
        }),
      });
      const data = await res.json();
      say(res.ok ? `Sent → ${JSON.stringify(data)}` : `Send failed: ${JSON.stringify(data)}`);
    } catch (e) {
      say(`Send failed: ${(e as Error).message}`);
    } finally {
      setBusy(false);
    }
  }

  return (
    <main style={styles.main}>
      <h1 style={styles.h1}>Push Relay — React demo</h1>
      <p style={styles.sub}>
        A separate app using <code>push-relay-browser</code> to subscribe (mode A) and{" "}
        <code>push-relay</code> (Node) on a tiny server to send.
      </p>

      <div style={styles.row}>
        <span style={{ ...styles.pill, ...(subscribed ? styles.on : styles.off) }}>
          {subscribed ? "● subscribed" : "○ not subscribed"}
        </span>
      </div>

      <div style={styles.buttons}>
        {!subscribed ? (
          <button style={styles.primary} onClick={subscribe} disabled={busy}>
            Enable notifications
          </button>
        ) : (
          <>
            <button style={styles.primary} onClick={sendTest} disabled={busy}>
              Send test notification
            </button>
            <button style={styles.ghost} onClick={unsubscribe} disabled={busy}>
              Turn off
            </button>
          </>
        )}
      </div>

      <pre style={styles.logbox}>{log.join("\n") || "logs appear here…"}</pre>
    </main>
  );
}

const styles: Record<string, React.CSSProperties> = {
  main: { maxWidth: 560, margin: "10vh auto", padding: 24, fontFamily: "system-ui, sans-serif", color: "#121826" },
  h1: { fontSize: "1.6rem", margin: 0 },
  sub: { color: "#565E72", lineHeight: 1.5 },
  row: { margin: "16px 0" },
  pill: { fontFamily: "monospace", fontSize: ".85rem", padding: "5px 12px", borderRadius: 999 },
  on: { background: "#E4ECFD", color: "#1E52C7" },
  off: { background: "#EDF1F7", color: "#565E72" },
  buttons: { display: "flex", gap: 12, flexWrap: "wrap" },
  primary: { padding: "12px 20px", borderRadius: 12, border: "none", background: "#2F6FED", color: "#fff", fontWeight: 650, cursor: "pointer" },
  ghost: { padding: "12px 20px", borderRadius: 12, border: "1px solid #E1E6EF", background: "#EDF1F7", cursor: "pointer" },
  logbox: { marginTop: 24, background: "#F5F6F8", border: "1px solid #E1E6EF", borderRadius: 12, padding: 16, fontSize: ".8rem", whiteSpace: "pre-wrap", minHeight: 80 },
};

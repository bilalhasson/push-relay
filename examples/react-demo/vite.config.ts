import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// The Node send-server (server.mjs) runs on :8787; proxy /api to it so the
// browser only ever talks to its own origin for sending.
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      "/api": "http://localhost:8787",
    },
  },
});

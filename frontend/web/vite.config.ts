import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";
import type { ProxyOptions } from "vite";

const bff = "http://127.0.0.1:3001";
const events: ProxyOptions = {
  target: bff,
  configure(proxy) {
    // Forward an abrupt upstream close even after SSE headers were sent.
    proxy.on("proxyRes", (upstream, _req, browser) => {
      upstream.once("close", () => {
        if (!upstream.complete) browser.destroy();
      });
    });
  },
};
const local = {
  host: "127.0.0.1",
  port: 5173,
  strictPort: true,
  cors: false,
  proxy: {
    "/events": events,
    "/api": bff,
    "/character": "http://127.0.0.1:8090",
    "/talk": { target: "ws://127.0.0.1:8090", ws: true },
  },
};

export default {
  plugins: [react(), tailwindcss()],
  server: local,
  preview: local,
  worker: { format: "es" as const },
  build: { rollupOptions: { input: ["index.html", "chat.html"] } },
};

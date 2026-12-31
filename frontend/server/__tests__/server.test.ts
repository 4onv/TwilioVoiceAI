import http from "node:http";
import { afterEach, describe, expect, it } from "vitest";
import { WebSocket, WebSocketServer } from "ws";
import {
  BoothSseEvent,
  BoothSseEventSchema,
  DEMO_SCENARIOS,
  HealthResponseSchema,
} from "@levi/shared/protocol";
import { parseConfig } from "../config.js";
import { createBff } from "../index.js";

const SENTINEL_TOKEN = "SENTINEL_SECRET_TOKEN_9876543210_DO_NOT_LEAK";

interface SseCollector {
  events: BoothSseEvent[];
  comments: string[];
  close: () => void;
}

function openSse(
  port: number,
  extraHeaders?: Record<string, string>
): Promise<SseCollector> {
  return new Promise((resolve, reject) => {
    const events: BoothSseEvent[] = [];
    const comments: string[] = [];
    let buffer = "";

    const req = http.get(
      {
        host: "127.0.0.1",
        port,
        path: "/events",
        headers: extraHeaders,
      },
      (res) => {
        if (res.statusCode !== 200) {
          let body = "";
          res.on("data", (c) => (body += c.toString()));
          res.on("end", () => reject(new Error(`HTTP ${res.statusCode}: ${body}`)));
          return;
        }
        res.setEncoding("utf8");
        res.on("data", (chunk: string) => {
          buffer += chunk;
          const frames = buffer.split("\n\n");
          buffer = frames.pop() ?? "";
          for (const frame of frames) {
            const lines = frame.split("\n");
            if (lines.every((l) => l.startsWith(":"))) {
              comments.push(lines.join("\n"));
              continue;
            }
            let dataLine = "";
            for (const line of lines) {
              if (line.startsWith("data:")) {
                dataLine += line.slice(5).trim();
              }
            }
            if (dataLine) {
              events.push(BoothSseEventSchema.parse(JSON.parse(dataLine)));
            }
          }
        });
        resolve({
          events,
          comments,
          close: () => {
            req.destroy();
          },
        });
      }
    );
    req.on("error", reject);
  });
}

function httpRequest(options: {
  port: number;
  method: "GET" | "POST";
  path: string;
  headers?: Record<string, string>;
}): Promise<{ status: number; body: string }> {
  return new Promise((resolve, reject) => {
    const req = http.request(
      {
        host: "127.0.0.1",
        port: options.port,
        method: options.method,
        path: options.path,
        headers: options.headers,
      },
      (res) => {
        let body = "";
        res.setEncoding("utf8");
        res.on("data", (chunk) => (body += chunk));
        res.on("end", () => resolve({ status: res.statusCode ?? 0, body }));
      }
    );
    req.on("error", reject);
    req.end();
  });
}

async function waitFor(predicate: () => boolean, timeoutMs = 4_000): Promise<void> {
  const deadline = Date.now() + timeoutMs;
  while (Date.now() < deadline) {
    if (predicate()) {
      return;
    }
    await new Promise((r) => setTimeout(r, 15));
  }
  throw new Error("Timed out waiting for condition");
}

describe("BFF HTTP & SSE server", () => {
  const cleanups: Array<() => Promise<void> | void> = [];

  afterEach(async () => {
    while (cleanups.length > 0) {
      await cleanups.pop()!();
    }
  });

  it("enforces Host & Origin validation, serves health/heartbeat, and shares Demo state across two tabs", async () => {
    const config = parseConfig({ BOOTH_MODE: "demo", PORT: "0" });
    config.heartbeatMs = 80;
    const bff = createBff({ config, simulatorSpeedScale: 0.005 });
    const { port } = await bff.start();
    cleanups.push(() => bff.stop());

    // Minimal health payload
    const health = await httpRequest({ port, method: "GET", path: "/api/health" });
    expect(health.status).toBe(200);
    expect(HealthResponseSchema.parse(JSON.parse(health.body))).toEqual({
      status: "ok",
      mode: "demo",
      ready: true,
    });

    // Foreign Host rejected before sending data
    const badHost = await httpRequest({
      port,
      method: "GET",
      path: "/api/health",
      headers: { Host: "evil.example.com" },
    });
    expect(badHost.status).toBe(403);
    expect(badHost.body).toContain("INVALID_HOST");

    // Foreign Origin rejected on GET /events before opening SSE stream or sending data
    await expect(openSse(port, { Origin: "https://evil.example.com" })).rejects.toThrow(
      /HTTP 403.*INVALID_ORIGIN/
    );
    await expect(openSse(port, { Host: "evil.example.com" })).rejects.toThrow(
      /HTTP 403.*INVALID_HOST/
    );

    // Allowed loopback Origin works on GET /events
    const originTab = await openSse(port, { Origin: "http://127.0.0.1:5173" });
    cleanups.push(() => originTab.close());
    await waitFor(() => originTab.events.length >= 1);
    expect(originTab.events[0]?.type).toBe("snapshot");

    // Missing or foreign Origin rejected on POST
    const noOrigin = await httpRequest({
      port,
      method: "POST",
      path: "/api/demo/reset",
    });
    expect(noOrigin.status).toBe(403);
    expect(noOrigin.body).toContain("INVALID_ORIGIN");

    const badOrigin = await httpRequest({
      port,
      method: "POST",
      path: "/api/demo/reset",
      headers: { Origin: "https://evil.example.com" },
    });
    expect(badOrigin.status).toBe(403);

    // Resync disabled in demo mode
    const resyncInDemo = await httpRequest({
      port,
      method: "POST",
      path: "/api/resync",
      headers: { Origin: "http://127.0.0.1:5173" },
    });
    expect(resyncInDemo.status).toBe(403);
    expect(resyncInDemo.body).toContain("MODE_DISABLED");

    // Two concurrent tabs receive immediate snapshot, heartbeat, and shared demo events
    const tab1 = await openSse(port);
    const tab2 = await openSse(port);
    cleanups.push(() => tab1.close());
    cleanups.push(() => tab2.close());

    await waitFor(() => tab1.events.length >= 1 && tab2.events.length >= 1);
    expect(tab1.events[0]?.type).toBe("snapshot");
    expect(tab2.events[0]?.type).toBe("snapshot");

    await waitFor(() => tab1.comments.some((c) => c.includes("heartbeat")));

    // Invalid scenario name returns 400
    const badScenario = await httpRequest({
      port,
      method: "POST",
      path: "/api/demo/scenario/not_real",
      headers: { Origin: "http://127.0.0.1:5173" },
    });
    expect(badScenario.status).toBe(400);
    expect(badScenario.body).toContain("INVALID_SCENARIO");

    // Run every scenario deterministically and verify remembered_follow_up has 2 distinct call IDs
    for (const scenario of DEMO_SCENARIOS) {
      const expectedEndedCount =
        scenario === "remembered_follow_up" || scenario === "concurrent_calls" ? 2 : 1;
      const startIndex1 = tab1.events.length;
      const res = await httpRequest({
        port,
        method: "POST",
        path: `/api/demo/scenario/${scenario}`,
        headers: { Origin: "http://127.0.0.1:5173" },
      });
      expect(res.status).toBe(200);

      await waitFor(() => {
        const recent = tab1.events.slice(startIndex1);
        const endedCount = recent.filter(
          (e) => e.type === "agent.state" && e.state === "ended"
        ).length;
        return endedCount >= expectedEndedCount;
      });

      if (scenario === "remembered_follow_up") {
        const recentStates = tab1.events
          .slice(startIndex1)
          .filter((e) => e.type === "agent.state");
        const checkInIds = new Set(
          recentStates.filter((e) => e.scene === "CHECK_IN").map((e) => e.id)
        );
        const followUpIds = new Set(
          recentStates.filter((e) => e.scene === "FOLLOW_UP").map((e) => e.id)
        );
        expect(checkInIds.size).toBe(1);
        expect(followUpIds.size).toBe(1);
        expect([...checkInIds][0]).not.toBe([...followUpIds][0]);
      }
    }

    // Both tabs observed the exact same shared event sequence
    await waitFor(() => {
      const s1 = tab1.events.filter((e) => e.type === "agent.state").length;
      const s2 = tab2.events.filter((e) => e.type === "agent.state").length;
      return s1 > 20 && s1 === s2;
    });

    // Both start and reset broadcast an empty snapshot. HTTP can finish before
    // either SSE reader catches up, so count both frames from before the start.
    const tabs = [tab1, tab2];
    const before = tabs.map((tab) => tab.events.length);
    const startRes = await httpRequest({
      port,
      method: "POST",
      path: "/api/demo/scenario/reconnect_recovery",
      headers: { Origin: "http://127.0.0.1:5173" },
    });
    expect(startRes.status).toBe(200);
    await waitFor(() =>
      tabs.every((tab, index) =>
        tab.events.slice(before[index]).some((frame) => frame.type === "snapshot")
      )
    );
    const resetRes = await httpRequest({
      port,
      method: "POST",
      path: "/api/demo/reset",
      headers: { Origin: "http://127.0.0.1:5173" },
    });
    expect(resetRes.status).toBe(200);
    await waitFor(() =>
      tabs.every((tab, index) => {
        const frames = tab.events.slice(before[index]);
        return frames.filter((frame) => frame.type === "snapshot").length >= 2;
      })
    );
    const countAfterReset = tabs.map((tab, index) => {
      const frames = tab.events.slice(before[index]);
      const snapshots = frames.filter((frame) => frame.type === "snapshot");
      expect(snapshots).toHaveLength(2);
      expect(frames.at(-1)).toBe(snapshots[1]);
      expect(snapshots[1]).toMatchObject({ calls: [], timeline: [] });
      return tab.events.length;
    });
    await new Promise((r) => setTimeout(r, 120));
    expect(tabs.map((tab) => tab.events.length)).toEqual(countAfterReset);
  });

  it("runs Live mode exclusively, supports rate-limited Resync, and never leaks STATE_TOKEN", async () => {
    let wsConnections = 0;
    const activeUpstreamSockets = new Set<WebSocket>();
    const upstreamServer = http.createServer();
    const wss = new WebSocketServer({ noServer: true });

    upstreamServer.on("upgrade", (req, socket, head) => {
      if (req.headers.authorization !== `Bearer ${SENTINEL_TOKEN}`) {
        socket.write("HTTP/1.1 403 Forbidden\r\n\r\n");
        socket.destroy();
        return;
      }
      wss.handleUpgrade(req, socket, head, (ws) => {
        wsConnections += 1;
        activeUpstreamSockets.add(ws);
        ws.on("close", () => activeUpstreamSockets.delete(ws));
        ws.send(
          JSON.stringify({
            type: "snapshot",
            calls: [
              {
                type: "agent.state",
                id: `live-call-${wsConnections}`,
                scene: "FOLLOW_UP",
                state: "sent",
              },
            ],
          })
        );
      });
    });

    await new Promise<void>((resolve) => upstreamServer.listen(0, "127.0.0.1", () => resolve()));
    const upstreamPort = (upstreamServer.address() as { port: number }).port;
    cleanups.push(async () => {
      for (const s of activeUpstreamSockets) s.terminate();
      await new Promise<void>((r) => wss.close(() => r()));
      await new Promise<void>((r) => upstreamServer.close(() => r()));
    });

    const logs: string[] = [];
    const config = parseConfig({
      BOOTH_MODE: "live",
      PORT: "0",
      STATE_WS_URL: `ws://127.0.0.1:${upstreamPort}/state`,
      STATE_TOKEN: SENTINEL_TOKEN,
    });
    config.resyncCooldownMs = 300;

    const bff = createBff({
      config,
      baseBackoffMs: 40,
      maxBackoffMs: 100,
      onLog: (m) => logs.push(m),
    });
    const { port } = await bff.start();
    cleanups.push(() => bff.stop());

    const sse = await openSse(port);
    cleanups.push(() => sse.close());

    await waitFor(() =>
      sse.events.some(
        (e) =>
          e.type === "snapshot" &&
          e.sourceStatus === "connected" &&
          e.calls.some((c) => c.id === "live-call-1")
      )
    );

    // Demo endpoints disabled in Live mode
    const demoInLive = await httpRequest({
      port,
      method: "POST",
      path: "/api/demo/scenario/happy_path",
      headers: { Origin: "http://127.0.0.1:5173" },
    });
    expect(demoInLive.status).toBe(403);
    expect(demoInLive.body).toContain("MODE_DISABLED");

    // Manual Resync reconnects upstream and delivers live-call-2 snapshot
    const resync1 = await httpRequest({
      port,
      method: "POST",
      path: "/api/resync",
      headers: { Origin: "http://127.0.0.1:5173" },
    });
    expect(resync1.status).toBe(200);
    expect(wsConnections).toBe(2);
    await waitFor(() =>
      sse.events.some((e) => e.type === "snapshot" && e.calls.some((c) => c.id === "live-call-2"))
    );

    // Immediate second resync is rate-limited (429)
    const resync2 = await httpRequest({
      port,
      method: "POST",
      path: "/api/resync",
      headers: { Origin: "http://127.0.0.1:5173" },
    });
    expect(resync2.status).toBe(429);
    expect(resync2.body).toContain("RATE_LIMITED");

    // Health shows live + ready
    const health = await httpRequest({ port, method: "GET", path: "/api/health" });
    expect(JSON.parse(health.body)).toEqual({ status: "ok", mode: "live", ready: true });

    // Browser SSE loss & reconnect: fresh snapshot delivered immediately before new deltas
    sse.close();
    await waitFor(() => bff.getSubscriberCount() === 0);
    const sseReconnected = await openSse(port);
    cleanups.push(() => sseReconnected.close());
    await waitFor(() => sseReconnected.events.length >= 1);
    expect(sseReconnected.events[0]?.type).toBe("snapshot");
    if (sseReconnected.events[0]?.type === "snapshot") {
      expect(sseReconnected.events[0].mode).toBe("live");
      expect(sseReconnected.events[0].calls.some((c) => c.id === "live-call-2")).toBe(true);
    }

    // Upstream WS loss in Live mode -> marks reconnecting (never falls back to simulated), then recovers
    for (const s of Array.from(activeUpstreamSockets)) {
      s.terminate();
    }
    await waitFor(() =>
      sseReconnected.events.some(
        (e) => e.type === "source.status" && e.sourceStatus === "reconnecting"
      )
    );
    await waitFor(() =>
      sseReconnected.events.some(
        (e) =>
          e.type === "snapshot" &&
          e.sourceStatus === "connected" &&
          e.calls.some((c) => c.id === "live-call-3")
      )
    );
    expect(
      sseReconnected.events.some(
        (e) =>
          (e.type === "snapshot" && e.sourceStatus === "simulated") ||
          (e.type === "source.status" && e.sourceStatus === "simulated")
      )
    ).toBe(false);

    // Sentinel token must NEVER appear anywhere in HTTP responses, SSE events, or logs
    const serialized = JSON.stringify({
      events: [...sse.events, ...sseReconnected.events],
      logs,
      responses: [demoInLive.body, resync1.body, resync2.body, health.body],
    });
    expect(serialized).not.toContain(SENTINEL_TOKEN);
  });
});

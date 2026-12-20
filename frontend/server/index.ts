import http from "node:http";
import path from "node:path";
import { fileURLToPath } from "node:url";
import express, { NextFunction, Request, Response } from "express";
import {
  ApiErrorCode,
  ApiErrorResponse,
  BoothSseEvent,
  DemoResetResponse,
  DemoScenarioNameSchema,
  DemoScenarioResponse,
  HealthResponse,
  ResyncResponse,
  SourceStatus,
  SourceStatusEvent,
} from "@levi/shared/protocol";
import {
  BffConfig,
  isLoopbackHostname,
  loadEnvFile,
  parseConfig,
} from "./config.js";
import { DemoSimulator } from "./simulator.js";
import { UpstreamStateClient } from "./stateClient.js";
import { BoothStore } from "./store.js";

interface SseSubscriber {
  res: Response;
  queue: string[];
  waitingDrain: boolean;
  closed: boolean;
}

export interface CreateBffOptions {
  config: BffConfig;
  simulatorSpeedScale?: number;
  baseBackoffMs?: number;
  maxBackoffMs?: number;
  resyncTimeoutMs?: number;
  initialSnapshotTimeoutMs?: number;
  onLog?: (message: string) => void;
}

export interface BffInstance {
  app: express.Express;
  server: http.Server;
  store: BoothStore;
  config: BffConfig;
  start: () => Promise<{ host: string; port: number }>;
  stop: () => Promise<void>;
  getSubscriberCount: () => number;
}

function sendError(res: Response, status: number, code: ApiErrorCode, message: string): void {
  const payload: ApiErrorResponse = { error: { code, message } };
  res.status(status).json(payload);
}

function formatSseFrame(event: BoothSseEvent): string {
  return `event: ${event.type}\ndata: ${JSON.stringify(event)}\n\n`;
}

function extractHostHostname(hostHeader: string | undefined): string | null {
  if (!hostHeader) {
    return null;
  }
  try {
    const parsed = new URL(`http://${hostHeader.trim()}`);
    return parsed.hostname;
  } catch {
    return null;
  }
}

export function createBff(options: CreateBffOptions): BffInstance {
  const { config } = options;
  const onLog = options.onLog ?? (() => {});
  const store = new BoothStore(config.mode);
  const subscribers = new Set<SseSubscriber>();
  let boundPort = config.port;
  let lastResyncAt = 0;
  let heartbeatTimer: NodeJS.Timeout | null = null;

  function removeSubscriber(sub: SseSubscriber): void {
    if (sub.closed) {
      return;
    }
    sub.closed = true;
    sub.queue.length = 0;
    subscribers.delete(sub);
    if (!sub.res.writableEnded) {
      sub.res.end();
    }
  }

  function flushSubscriber(sub: SseSubscriber): void {
    if (sub.closed || sub.waitingDrain) {
      return;
    }
    while (sub.queue.length > 0 && !sub.closed) {
      const next = sub.queue.shift()!;
      const ok = sub.res.write(next);
      if (!ok) {
        sub.waitingDrain = true;
        sub.res.once("drain", () => {
          sub.waitingDrain = false;
          flushSubscriber(sub);
        });
        return;
      }
    }
  }

  function enqueueFrame(sub: SseSubscriber, frame: string): void {
    if (sub.closed) {
      return;
    }
    if (sub.queue.length >= config.maxSubscriberQueue) {
      onLog("Disconnecting slow SSE subscriber for resync");
      removeSubscriber(sub);
      return;
    }
    sub.queue.push(frame);
    flushSubscriber(sub);
  }

  function broadcastEvent(event: BoothSseEvent): void {
    const frame = formatSseFrame(event);
    for (const sub of Array.from(subscribers)) {
      enqueueFrame(sub, frame);
    }
  }

  function broadcastComment(comment: string): void {
    const frame = `: ${comment}\n\n`;
    for (const sub of Array.from(subscribers)) {
      enqueueFrame(sub, frame);
    }
  }

  function updateSourceStatus(status: SourceStatus): void {
    if (store.setSourceStatus(status)) {
      const ev: SourceStatusEvent = {
        type: "source.status",
        sourceStatus: status,
      };
      broadcastEvent(ev);
    }
  }

  let simulator: DemoSimulator | null = null;
  let stateClient: UpstreamStateClient | null = null;

  if (config.mode === "demo") {
    simulator = new DemoSimulator({
      speedScale: options.simulatorSpeedScale ?? 1,
      onReset: () => {
        const snap = store.reset();
        broadcastEvent(snap);
      },
      onEmit: (ev) => {
        const delta = store.applyAgentState(ev);
        broadcastEvent(delta);
      },
    });
  } else {
    stateClient = new UpstreamStateClient({
      url: config.stateWsUrl,
      token: config.stateToken,
      baseBackoffMs: options.baseBackoffMs,
      maxBackoffMs: options.maxBackoffMs,
      resyncTimeoutMs: options.resyncTimeoutMs,
      initialSnapshotTimeoutMs: options.initialSnapshotTimeoutMs,
      onStatus: (status) => {
        updateSourceStatus(status);
      },
      onSnapshot: (upstreamSnap) => {
        store.setSourceStatus("connected");
        const snap = store.applyUpstreamSnapshot(upstreamSnap.calls);
        broadcastEvent(snap);
      },
      onAgentState: (upstreamEv) => {
        const delta = store.applyAgentState(upstreamEv);
        broadcastEvent(delta);
      },
      onLog,
    });
  }

  const app = express();
  app.disable("x-powered-by");

  function isAllowedOrigin(originHeader: string): boolean {
    let parsed: URL;
    try {
      parsed = new URL(originHeader);
    } catch {
      return false;
    }

    const allowedSet = new Set([
      ...config.allowedOrigins,
      `http://127.0.0.1:${boundPort}`,
      `http://localhost:${boundPort}`,
    ]);
    return parsed.protocol === "http:" && allowedSet.has(parsed.origin);
  }

  // Validate Host and reject any foreign Origin on every request before sending data.
  app.use((req: Request, res: Response, next: NextFunction) => {
    const hostname = extractHostHostname(req.headers.host);
    if (!hostname || !isLoopbackHostname(hostname)) {
      sendError(res, 403, "INVALID_HOST", "Loopback Host header required");
      return;
    }
    const originHeader = req.headers.origin;
    if (originHeader !== undefined) {
      if (typeof originHeader !== "string" || !isAllowedOrigin(originHeader)) {
        sendError(res, 403, "INVALID_ORIGIN", "Origin not allowed");
        return;
      }
    }
    next();
  });

  // Require an explicit loopback Origin header on every state-changing POST request.
  function requireLoopbackOrigin(req: Request, res: Response, next: NextFunction): void {
    const originHeader = req.headers.origin;
    if (!originHeader || typeof originHeader !== "string" || !isAllowedOrigin(originHeader)) {
      sendError(res, 403, "INVALID_ORIGIN", "Loopback Origin header required");
      return;
    }
    next();
  }

  app.get("/api/health", (_req: Request, res: Response) => {
    const ready =
      config.mode === "demo"
        ? true
        : store.getSourceStatus() === "connected";
    const body: HealthResponse = {
      status: "ok",
      mode: config.mode,
      ready,
    };
    res.setHeader("Cache-Control", "no-store");
    res.json(body);
  });

  app.get("/events", (req: Request, res: Response) => {
    res.status(200);
    res.setHeader("Content-Type", "text/event-stream; charset=utf-8");
    res.setHeader("Cache-Control", "no-cache, no-transform");
    res.setHeader("Connection", "keep-alive");
    res.setHeader("X-Accel-Buffering", "no");
    res.flushHeaders();

    const sub: SseSubscriber = {
      res,
      queue: [],
      waitingDrain: false,
      closed: false,
    };
    subscribers.add(sub);

    req.on("close", () => {
      removeSubscriber(sub);
    });
    res.on("error", () => {
      removeSubscriber(sub);
    });

    // Send an immediate complete snapshot before any deltas.
    enqueueFrame(sub, formatSseFrame(store.getSnapshot()));
  });

  app.post("/api/resync", requireLoopbackOrigin, async (_req: Request, res: Response) => {
    if (config.mode !== "live" || !stateClient) {
      sendError(res, 403, "MODE_DISABLED", "Resync is available in live mode only");
      return;
    }

    const now = Date.now();
    if (now - lastResyncAt < config.resyncCooldownMs) {
      sendError(res, 429, "RATE_LIMITED", "Please wait before requesting another resync");
      return;
    }
    lastResyncAt = now;

    try {
      await stateClient.resync();
      const body: ResyncResponse = {
        ok: true,
        sourceStatus: store.getSourceStatus(),
      };
      res.json(body);
    } catch {
      sendError(res, 503, "UPSTREAM_UNAVAILABLE", "Unable to refresh snapshot from upstream");
    }
  });

  app.post("/api/demo/scenario/:name", requireLoopbackOrigin, (req: Request, res: Response) => {
    if (config.mode !== "demo" || !simulator) {
      sendError(res, 403, "MODE_DISABLED", "Demo controls are disabled in live mode");
      return;
    }

    const parsed = DemoScenarioNameSchema.safeParse(req.params.name);
    if (!parsed.success) {
      sendError(res, 400, "INVALID_SCENARIO", "Unknown demo scenario");
      return;
    }

    simulator.start(parsed.data);
    const body: DemoScenarioResponse = {
      ok: true,
      scenario: parsed.data,
    };
    res.json(body);
  });

  app.post("/api/demo/reset", requireLoopbackOrigin, (_req: Request, res: Response) => {
    if (config.mode !== "demo" || !simulator) {
      sendError(res, 403, "MODE_DISABLED", "Demo controls are disabled in live mode");
      return;
    }

    simulator.reset();
    const body: DemoResetResponse = { ok: true };
    res.json(body);
  });

  const server = http.createServer(app);

  async function start(): Promise<{ host: string; port: number }> {
    await new Promise<void>((resolve, reject) => {
      server.once("error", reject);
      server.listen(config.port, config.host, () => {
        server.off("error", reject);
        resolve();
      });
    });

    const address = server.address();
    if (address && typeof address === "object") {
      boundPort = address.port;
    }

    heartbeatTimer = setInterval(() => {
      broadcastComment("heartbeat");
    }, config.heartbeatMs);
    heartbeatTimer.unref();

    stateClient?.start();
    onLog(`Booth BFF listening on http://${config.host}:${boundPort} (mode=${config.mode})`);
    return { host: config.host, port: boundPort };
  }

  async function stop(): Promise<void> {
    if (heartbeatTimer) {
      clearInterval(heartbeatTimer);
      heartbeatTimer = null;
    }
    simulator?.stop();
    stateClient?.stop();

    for (const sub of Array.from(subscribers)) {
      removeSubscriber(sub);
    }

    await new Promise<void>((resolve) => {
      if (!server.listening) {
        resolve();
        return;
      }
      server.close(() => resolve());
    });
  }

  return {
    app,
    server,
    store,
    config,
    start,
    stop,
    getSubscriberCount: () => subscribers.size,
  };
}

function isMainModule(): boolean {
  if (!process.argv[1]) {
    return false;
  }
  return path.resolve(process.argv[1]) === path.resolve(fileURLToPath(import.meta.url));
}

if (isMainModule()) {
  loadEnvFile();
  const config = parseConfig(process.env);
  const bff = createBff({
    config,
    onLog: (msg) => console.log(`[booth-bff] ${msg}`),
  });

  const shutdown = async () => {
    await bff.stop();
    process.exit(0);
  };
  process.once("SIGINT", shutdown);
  process.once("SIGTERM", shutdown);

  bff.start().catch((err: unknown) => {
    const message = err instanceof Error ? err.message : "Failed to start BFF";
    console.error(`[booth-bff] ${message}`);
    process.exit(1);
  });
}

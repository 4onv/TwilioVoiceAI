import type { IncomingMessage } from "node:http";
import WebSocket from "ws";
import {
  SourceStatus,
  UpstreamAgentState,
  UpstreamMessageSchema,
  UpstreamSnapshot,
} from "@levi/shared/protocol";

export interface StateClientOptions {
  url: string;
  token: string;
  baseBackoffMs?: number;
  maxBackoffMs?: number;
  jitterRatio?: number;
  resyncTimeoutMs?: number;
  initialSnapshotTimeoutMs?: number;
  onStatus: (status: SourceStatus) => void;
  onSnapshot: (snapshot: UpstreamSnapshot) => void;
  onAgentState: (event: UpstreamAgentState) => void;
  onLog?: (message: string) => void;
}

interface ResyncWaiter {
  resolve: () => void;
  reject: (err: Error) => void;
  timer: NodeJS.Timeout;
}

/**
 * Strictly read-only upstream WebSocket client for FastAPI `/state`.
 * - Sends `Authorization: Bearer <STATE_TOKEN>` on handshake.
 * - Never sends any application messages upstream (normal WS control frames only).
 * - Waits for a fresh `snapshot` before reporting `connected`.
 * - Ignores messages/events from superseded sockets via a generation counter.
 * - Stops retrying automatically on explicit authentication failures (401/403 or pre-snapshot 1008).
 */
export class UpstreamStateClient {
  private readonly url: string;
  private readonly token: string;
  private readonly baseBackoffMs: number;
  private readonly maxBackoffMs: number;
  private readonly jitterRatio: number;
  private readonly resyncTimeoutMs: number;
  private readonly initialSnapshotTimeoutMs: number;
  private readonly onStatus: (status: SourceStatus) => void;
  private readonly onSnapshot: (snapshot: UpstreamSnapshot) => void;
  private readonly onAgentState: (event: UpstreamAgentState) => void;
  private readonly onLog: (message: string) => void;

  private ws: WebSocket | null = null;
  private generation = 0;
  private attempt = 0;
  private lastSeq: number | null = null;
  private hasReceivedSnapshotEver = false;
  private currentSocketGotSnapshot = false;
  private stopped = false;
  private authFailed = false;
  private reconnectTimer: NodeJS.Timeout | null = null;
  private snapshotTimer: NodeJS.Timeout | null = null;
  private resyncWaiters: ResyncWaiter[] = [];

  constructor(options: StateClientOptions) {
    this.url = options.url;
    this.token = options.token;
    this.baseBackoffMs = options.baseBackoffMs ?? 500;
    this.maxBackoffMs = options.maxBackoffMs ?? 30_000;
    this.jitterRatio = options.jitterRatio ?? 0.25;
    this.resyncTimeoutMs = options.resyncTimeoutMs ?? 5_000;
    this.initialSnapshotTimeoutMs = options.initialSnapshotTimeoutMs ?? 5_000;
    this.onStatus = options.onStatus;
    this.onSnapshot = options.onSnapshot;
    this.onAgentState = options.onAgentState;
    this.onLog = options.onLog ?? (() => {});
  }

  start(): void {
    this.stopped = false;
    this.authFailed = false;
    this.attempt = 0;
    this.connectNow(this.hasReceivedSnapshotEver ? "reconnecting" : "connecting");
  }

  stop(): void {
    this.stopped = true;
    this.clearReconnectTimer();
    this.clearSnapshotTimer();
    this.generation += 1;
    this.lastSeq = null;
    this.closeActiveSocket();
    this.rejectResyncWaiters(new Error("Upstream client stopped"));
    this.onStatus("offline");
  }

  /**
   * Reopen the upstream socket and wait for a fresh snapshot before resolving.
   */
  async resync(): Promise<void> {
    if (this.stopped) {
      throw new Error("Upstream client is stopped");
    }
    this.clearReconnectTimer();
    this.authFailed = false;
    this.attempt = 0;

    return new Promise<void>((resolve, reject) => {
      const timer = setTimeout(() => {
        this.resyncWaiters = this.resyncWaiters.filter((w) => w.timer !== timer);
        reject(new Error("Timed out waiting for fresh upstream snapshot"));
      }, this.resyncTimeoutMs);

      this.resyncWaiters.push({ resolve, reject, timer });
      this.connectNow("reconnecting");
    });
  }

  private connectNow(pendingStatus: "connecting" | "reconnecting"): void {
    if (this.stopped) {
      return;
    }
    this.clearReconnectTimer();
    this.clearSnapshotTimer();
    this.generation += 1;
    const gen = this.generation;
    this.lastSeq = null;
    this.closeActiveSocket();
    this.currentSocketGotSnapshot = false;
    this.onStatus(pendingStatus);

    const ws = new WebSocket(this.url, {
      headers: {
        Authorization: `Bearer ${this.token}`,
      },
      handshakeTimeout: 5_000,
    });
    this.ws = ws;
    let socketClosed = false;

    ws.on("open", () => {
      if (gen !== this.generation || this.stopped || socketClosed || this.currentSocketGotSnapshot) {
        return;
      }
      this.clearSnapshotTimer();
      this.snapshotTimer = setTimeout(() => {
        this.snapshotTimer = null;
        if (
          gen !== this.generation ||
          this.stopped ||
          socketClosed ||
          this.currentSocketGotSnapshot
        ) {
          return;
        }
        socketClosed = true;
        if (this.ws === ws) {
          this.ws = null;
        }
        try {
          ws.terminate();
        } catch {
          // Ignore cleanup errors.
        }
        this.onLog("Upstream connected without sending initial snapshot; scheduling reconnect");
        this.onStatus("reconnecting");
        this.rejectResyncWaiters(new Error("Timed out waiting for initial upstream snapshot"));
        this.scheduleReconnect();
      }, this.initialSnapshotTimeoutMs);
    });

    ws.on("unexpected-response", (_req, res: IncomingMessage) => {
      if (gen !== this.generation || this.stopped || socketClosed) {
        res.resume();
        return;
      }
      socketClosed = true;
      this.clearSnapshotTimer();
      res.resume();
      if (this.ws === ws) {
        this.ws = null;
      }
      try {
        ws.terminate();
      } catch {
        // Ignore cleanup errors.
      }

      const status = res.statusCode ?? 0;
      if (status === 401 || status === 403) {
        this.authFailed = true;
        this.onLog(`Upstream rejected handshake with HTTP ${status}`);
        this.onStatus("auth_error");
        this.rejectResyncWaiters(new Error("Upstream authentication failed"));
        return;
      }

      this.onLog(`Upstream transient HTTP response ${status}; scheduling reconnect`);
      this.onStatus("reconnecting");
      this.rejectResyncWaiters(new Error(`Upstream returned HTTP ${status}`));
      this.scheduleReconnect();
    });

    ws.on("message", (raw: WebSocket.RawData) => {
      if (gen !== this.generation || this.stopped) {
        return;
      }
      let json: unknown;
      try {
        const text = typeof raw === "string" ? raw : raw.toString("utf8");
        json = JSON.parse(text);
      } catch {
        this.onLog("Ignored non-JSON frame from upstream");
        return;
      }

      const parsed = UpstreamMessageSchema.safeParse(json);
      if (!parsed.success) {
        this.onLog("Ignored invalid upstream payload");
        return;
      }

      const msg = parsed.data;
      if (msg.type === "snapshot") {
        this.clearSnapshotTimer();
        this.hasReceivedSnapshotEver = true;
        this.currentSocketGotSnapshot = true;
        this.lastSeq = msg.seq ?? null;
        this.attempt = 0;
        this.onSnapshot(msg);
        this.resolveResyncWaiters();
      } else {
        if (!this.currentSocketGotSnapshot) {
          this.onLog("Ignored upstream delta before initial snapshot");
          return;
        }
        if (msg.seq !== undefined) {
          if (this.lastSeq !== null) {
            if (msg.seq > this.lastSeq + 1) {
              socketClosed = true;
              this.handleSequenceGap(ws, msg.seq - this.lastSeq - 1);
              return;
            }
            if (msg.seq <= this.lastSeq) {
              this.onLog(`Ignored stale upstream state seq ${msg.seq} (last ${this.lastSeq})`);
              return;
            }
          }
          this.lastSeq = msg.seq;
        }
        this.onAgentState(msg);
      }
    });

    ws.on("error", () => {
      if (gen !== this.generation || this.stopped) {
        return;
      }
      // Never log raw error objects that might include auth headers; close handler drives retry.
      this.onLog("Upstream WebSocket transport error");
    });

    ws.on("close", (code: number) => {
      if (gen !== this.generation || this.stopped || socketClosed) {
        return;
      }
      socketClosed = true;
      this.clearSnapshotTimer();
      if (this.ws === ws) {
        this.ws = null;
      }

      if (this.authFailed || (code === 1008 && !this.currentSocketGotSnapshot)) {
        this.authFailed = true;
        this.onStatus("auth_error");
        this.rejectResyncWaiters(new Error("Upstream authentication failed"));
        return;
      }

      this.onStatus("reconnecting");
      this.scheduleReconnect();
    });
  }

  private handleSequenceGap(ws: WebSocket, missed: number): void {
    this.clearSnapshotTimer();
    // Bump generation before closing so late frames or close events from this socket are ignored.
    this.generation += 1;
    this.lastSeq = null;
    this.currentSocketGotSnapshot = false;
    if (this.ws === ws) {
      this.ws = null;
    }
    try {
      ws.terminate();
    } catch {
      // Ignore cleanup errors.
    }
    this.onLog(
      `Detected ${missed} missed upstream state update(s); closing socket and scheduling resync`
    );
    this.onStatus("reconnecting");
    this.scheduleReconnect();
  }

  private scheduleReconnect(): void {
    if (this.stopped || this.authFailed) {
      return;
    }
    this.clearReconnectTimer();
    const exp = Math.min(this.maxBackoffMs, this.baseBackoffMs * 2 ** this.attempt);
    const jitter = exp * this.jitterRatio * Math.random();
    const delayMs = Math.round(exp + jitter);
    this.attempt += 1;

    this.reconnectTimer = setTimeout(() => {
      this.reconnectTimer = null;
      this.connectNow("reconnecting");
    }, delayMs);
  }

  private clearReconnectTimer(): void {
    if (this.reconnectTimer) {
      clearTimeout(this.reconnectTimer);
      this.reconnectTimer = null;
    }
  }

  private clearSnapshotTimer(): void {
    if (this.snapshotTimer) {
      clearTimeout(this.snapshotTimer);
      this.snapshotTimer = null;
    }
  }

  private closeActiveSocket(): void {
    if (!this.ws) {
      return;
    }
    const old = this.ws;
    this.ws = null;
    try {
      if (old.readyState === WebSocket.OPEN || old.readyState === WebSocket.CONNECTING) {
        old.terminate();
      }
    } catch {
      // Ignore cleanup errors on already-closing sockets.
    }
  }

  private resolveResyncWaiters(): void {
    const waiters = this.resyncWaiters;
    this.resyncWaiters = [];
    for (const waiter of waiters) {
      clearTimeout(waiter.timer);
      waiter.resolve();
    }
  }

  private rejectResyncWaiters(err: Error): void {
    const waiters = this.resyncWaiters;
    this.resyncWaiters = [];
    for (const waiter of waiters) {
      clearTimeout(waiter.timer);
      waiter.reject(err);
    }
  }
}

import http from "node:http";
import { afterEach, describe, expect, it } from "vitest";
import { WebSocket, WebSocketServer } from "ws";
import { SourceStatus, UpstreamAgentState, UpstreamSnapshot } from "@levi/shared/protocol";
import { BoothStore } from "../store.js";
import { UpstreamStateClient } from "../stateClient.js";

const VALID_TOKEN = "t".repeat(32);

interface MockUpstream {
  url: string;
  receivedFromClient: string[];
  connectionCount: () => number;
  activeSockets: () => WebSocket[];
  setRejectAuth: (reject: boolean) => void;
  setTransientStatus: (status: number, remainingCount: number) => void;
  setSendSnapshotOnConnect: (send: boolean) => void;
  setSnapshotSeqProvider: (fn: (conn: number) => number | undefined) => void;
  close: () => Promise<void>;
}

async function startMockUpstream(): Promise<MockUpstream> {
  let rejectAuth = false;
  let transientStatus = 0;
  let transientRemaining = 0;
  let sendSnapshotOnConnect = true;
  let snapshotSeqProvider: (conn: number) => number | undefined = () => undefined;
  let connections = 0;
  const receivedFromClient: string[] = [];
  const sockets = new Set<WebSocket>();

  const httpServer = http.createServer();
  const wss = new WebSocketServer({ noServer: true });

  httpServer.on("upgrade", (req, socket, head) => {
    if (transientRemaining > 0) {
      transientRemaining -= 1;
      socket.write(`HTTP/1.1 ${transientStatus} Service Unavailable\r\nContent-Length: 0\r\n\r\n`);
      socket.destroy();
      return;
    }
    if (rejectAuth || req.headers.authorization !== `Bearer ${VALID_TOKEN}`) {
      socket.write("HTTP/1.1 403 Forbidden\r\n\r\n");
      socket.destroy();
      return;
    }
    wss.handleUpgrade(req, socket, head, (ws) => {
      wss.emit("connection", ws, req);
    });
  });

  wss.on("connection", (ws) => {
    connections += 1;
    sockets.add(ws);
    ws.on("message", (data) => {
      receivedFromClient.push(data.toString("utf8"));
    });
    ws.on("close", () => {
      sockets.delete(ws);
    });
    if (sendSnapshotOnConnect) {
      const seq = snapshotSeqProvider(connections);
      ws.send(
        JSON.stringify({
          type: "snapshot",
          ...(seq !== undefined ? { seq } : {}),
          calls: [
            {
              type: "agent.state",
              id: `conn-${connections}`,
              scene: "CHECK_IN",
              state: "thinking",
              phone: "+12025550111", // extra field must be stripped
            },
          ],
        })
      );
    } else {
      // Automatically re-enable snapshot on the next connection after simulating a silent open
      sendSnapshotOnConnect = true;
    }
  });

  await new Promise<void>((resolve) => {
    httpServer.listen(0, "127.0.0.1", () => resolve());
  });
  const addr = httpServer.address();
  const port = typeof addr === "object" && addr ? addr.port : 0;

  return {
    url: `ws://127.0.0.1:${port}/state`,
    receivedFromClient,
    connectionCount: () => connections,
    activeSockets: () => Array.from(sockets),
    setRejectAuth: (flag) => {
      rejectAuth = flag;
    },
    setTransientStatus: (status, remainingCount) => {
      transientStatus = status;
      transientRemaining = remainingCount;
    },
    setSendSnapshotOnConnect: (flag) => {
      sendSnapshotOnConnect = flag;
    },
    setSnapshotSeqProvider: (fn) => {
      snapshotSeqProvider = fn;
    },
    close: async () => {
      for (const ws of sockets) {
        ws.terminate();
      }
      await new Promise<void>((resolve) => wss.close(() => resolve()));
      await new Promise<void>((resolve) => httpServer.close(() => resolve()));
    },
  };
}

async function waitFor(predicate: () => boolean, timeoutMs = 3_000): Promise<void> {
  const deadline = Date.now() + timeoutMs;
  while (Date.now() < deadline) {
    if (predicate()) {
      return;
    }
    await new Promise((r) => setTimeout(r, 20));
  }
  throw new Error("Timed out waiting for condition");
}

describe("UpstreamStateClient", () => {
  const cleanups: Array<() => Promise<void> | void> = [];

  afterEach(async () => {
    while (cleanups.length > 0) {
      const fn = cleanups.pop()!;
      await fn();
    }
  });

  it("authenticates with Bearer token, stays read-only, strips unknown fields, and forwards deltas", async () => {
    const upstream = await startMockUpstream();
    cleanups.push(() => upstream.close());

    const statuses: SourceStatus[] = [];
    const snapshots: UpstreamSnapshot[] = [];
    const deltas: UpstreamAgentState[] = [];

    const client = new UpstreamStateClient({
      url: upstream.url,
      token: VALID_TOKEN,
      baseBackoffMs: 30,
      maxBackoffMs: 100,
      onStatus: (s) => statuses.push(s),
      onSnapshot: (snap) => snapshots.push(snap),
      onAgentState: (ev) => deltas.push(ev),
    });
    cleanups.push(() => client.stop());

    client.start();
    await waitFor(() => snapshots.length === 1);

    expect(statuses[0]).toBe("connecting");
    expect(snapshots[0]?.calls[0]).toEqual({
      type: "agent.state",
      id: "conn-1",
      scene: "CHECK_IN",
      state: "thinking",
    });

    // Send malformed frame (ignored) + valid delta
    const sock = upstream.activeSockets()[0]!;
    sock.send("not-json");
    sock.send(JSON.stringify({ type: "agent.state", id: "conn-1", scene: "HANG", state: "sent" }));
    await waitFor(() => deltas.length === 1);

    expect(deltas[0]?.scene).toBe("HANG");
    expect(deltas[0]?.state).toBe("sent");
    // Strictly read-only: client never sends any application frames
    expect(upstream.receivedFromClient).toEqual([]);
  });

  it("stops automatic retries on HTTP 403 auth failure", async () => {
    const upstream = await startMockUpstream();
    upstream.setRejectAuth(true);
    cleanups.push(() => upstream.close());

    const statuses: SourceStatus[] = [];
    const client = new UpstreamStateClient({
      url: upstream.url,
      token: "wrong-token-" + "z".repeat(25),
      baseBackoffMs: 25,
      maxBackoffMs: 50,
      onStatus: (s) => statuses.push(s),
      onSnapshot: () => {},
      onAgentState: () => {},
    });
    cleanups.push(() => client.stop());

    client.start();
    await waitFor(() => statuses.includes("auth_error"));

    const countBefore = statuses.length;
    await new Promise((r) => setTimeout(r, 150));
    expect(statuses.length).toBe(countBefore);
    expect(statuses.at(-1)).toBe("auth_error");
  });

  it("reconnects after upstream drop, ignores superseded sockets, and supports manual resync", async () => {
    const upstream = await startMockUpstream();
    cleanups.push(() => upstream.close());

    const statuses: SourceStatus[] = [];
    const snapshots: UpstreamSnapshot[] = [];
    const deltas: UpstreamAgentState[] = [];

    const client = new UpstreamStateClient({
      url: upstream.url,
      token: VALID_TOKEN,
      baseBackoffMs: 30,
      maxBackoffMs: 80,
      resyncTimeoutMs: 2_000,
      onStatus: (s) => statuses.push(s),
      onSnapshot: (snap) => snapshots.push(snap),
      onAgentState: (ev) => deltas.push(ev),
    });
    cleanups.push(() => client.stop());

    client.start();
    await waitFor(() => snapshots.length === 1);

    // Drop upstream socket -> should enter reconnecting and then recover with fresh snapshot
    upstream.activeSockets()[0]!.terminate();
    await waitFor(() => snapshots.length === 2);
    expect(statuses).toContain("reconnecting");
    expect(snapshots[1]?.calls[0]?.id).toBe("conn-2");

    // Manual resync reopens socket and waits for fresh snapshot
    const oldSock = upstream.activeSockets()[0]!;
    await client.resync();
    expect(snapshots.length).toBe(3);
    expect(snapshots[2]?.calls[0]?.id).toBe("conn-3");

    // Attempt sending from old socket (if still open) must be ignored
    if (oldSock.readyState === WebSocket.OPEN) {
      oldSock.send(
        JSON.stringify({ type: "agent.state", id: "stale-id", scene: "HANG", state: "sent" })
      );
      await new Promise((r) => setTimeout(r, 50));
      expect(deltas.some((d) => d.id === "stale-id")).toBe(false);
    }
  });

  it("recovers automatically after transient HTTP 503 handshake responses", async () => {
    const upstream = await startMockUpstream();
    upstream.setTransientStatus(503, 2);
    cleanups.push(() => upstream.close());

    const statuses: SourceStatus[] = [];
    const snapshots: UpstreamSnapshot[] = [];

    const client = new UpstreamStateClient({
      url: upstream.url,
      token: VALID_TOKEN,
      baseBackoffMs: 25,
      maxBackoffMs: 60,
      jitterRatio: 0,
      resyncTimeoutMs: 2_000,
      onStatus: (s) => statuses.push(s),
      onSnapshot: (snap) => snapshots.push(snap),
      onAgentState: () => {},
    });
    cleanups.push(() => client.stop());

    client.start();
    // Should NOT stall or mark auth_error; should retry through two 503s and recover on attempt 3
    await waitFor(() => snapshots.length === 1);
    expect(statuses).toContain("reconnecting");
    expect(statuses).not.toContain("auth_error");
    expect(snapshots[0]?.calls[0]?.id).toBe("conn-1");

    // Manual resync hitting a transient 503 rejects immediately AND still recovers in background
    upstream.setTransientStatus(503, 1);
    await expect(client.resync()).rejects.toThrow(/HTTP 503/);
    await waitFor(() => snapshots.length === 2);
    expect(snapshots[1]?.calls[0]?.id).toBe("conn-2");
    expect(statuses).not.toContain("auth_error");
  });

  it("times out and auto-reconnects when upstream opens WS without sending initial snapshot", async () => {
    const upstream = await startMockUpstream();
    upstream.setSendSnapshotOnConnect(false);
    cleanups.push(() => upstream.close());

    const statuses: SourceStatus[] = [];
    const snapshots: UpstreamSnapshot[] = [];

    const client = new UpstreamStateClient({
      url: upstream.url,
      token: VALID_TOKEN,
      baseBackoffMs: 25,
      maxBackoffMs: 60,
      jitterRatio: 0,
      initialSnapshotTimeoutMs: 80,
      resyncTimeoutMs: 2_000,
      onStatus: (s) => statuses.push(s),
      onSnapshot: (snap) => snapshots.push(snap),
      onAgentState: () => {},
    });
    cleanups.push(() => client.stop());

    client.start();
    // Connection #1 opens silently -> times out after 80ms -> switches to reconnecting -> recovers on conn-2
    await waitFor(() => snapshots.length === 1);
    expect(upstream.connectionCount()).toBe(2);
    expect(statuses).toContain("reconnecting");
    expect(statuses).not.toContain("auth_error");
    expect(snapshots[0]?.calls[0]?.id).toBe("conn-2");
  });

  it("ignores agent.state frames arriving before the initial snapshot", async () => {
    const upstream = await startMockUpstream();
    upstream.setSendSnapshotOnConnect(false);
    cleanups.push(() => upstream.close());

    const snapshots: UpstreamSnapshot[] = [];
    const deltas: UpstreamAgentState[] = [];
    const logs: string[] = [];

    const client = new UpstreamStateClient({
      url: upstream.url,
      token: VALID_TOKEN,
      baseBackoffMs: 50,
      maxBackoffMs: 100,
      initialSnapshotTimeoutMs: 2_000,
      onStatus: () => {},
      onSnapshot: (snap) => snapshots.push(snap),
      onAgentState: (ev) => deltas.push(ev),
      onLog: (msg) => logs.push(msg),
    });
    cleanups.push(() => client.stop());

    client.start();
    await waitFor(() => upstream.activeSockets().length === 1);
    const sock = upstream.activeSockets()[0]!;

    // Delta arriving before snapshot must be ignored.
    sock.send(
      JSON.stringify({
        type: "agent.state",
        seq: 1,
        id: "premature",
        scene: "CHECK_IN",
        state: "thinking",
      })
    );
    await waitFor(() => logs.some((l) => l.includes("before initial snapshot")));
    expect(deltas).toHaveLength(0);

    // Once the snapshot arrives, subsequent contiguous deltas apply normally.
    sock.send(JSON.stringify({ type: "snapshot", seq: 1, calls: [] }));
    await waitFor(() => snapshots.length === 1);
    sock.send(
      JSON.stringify({
        type: "agent.state",
        seq: 2,
        id: "after-snap",
        scene: "CHECK_IN",
        state: "sent",
      })
    );
    await waitFor(() => deltas.length === 1);
    expect(deltas[0]?.id).toBe("after-snap");
  });

  it("closes the old socket immediately on a seq gap, ignores late events from it, and resyncs via fresh snapshot", async () => {
    const upstream = await startMockUpstream();
    upstream.setSnapshotSeqProvider((conn) => (conn === 1 ? 10 : 20));
    cleanups.push(() => upstream.close());

    const store = new BoothStore("live");
    const statuses: SourceStatus[] = [];
    const snapshots: UpstreamSnapshot[] = [];
    const deltas: UpstreamAgentState[] = [];
    const logs: string[] = [];

    const client = new UpstreamStateClient({
      url: upstream.url,
      token: VALID_TOKEN,
      baseBackoffMs: 120,
      maxBackoffMs: 120,
      jitterRatio: 0,
      onStatus: (s) => {
        statuses.push(s);
        store.setSourceStatus(s);
      },
      onSnapshot: (snap) => {
        snapshots.push(snap);
        store.setSourceStatus("connected");
        store.applyUpstreamSnapshot(snap.calls);
      },
      onAgentState: (ev) => {
        deltas.push(ev);
        store.applyAgentState(ev);
      },
      onLog: (msg) => logs.push(msg),
    });
    cleanups.push(() => client.stop());

    client.start();
    await waitFor(() => snapshots.length === 1);
    expect(snapshots[0]?.seq).toBe(10);

    const oldSock = upstream.activeSockets()[0]!;
    let oldSocketClosed = false;
    oldSock.once("close", () => {
      oldSocketClosed = true;
    });

    // Contiguous update (seq 11) applies normally
    oldSock.send(
      JSON.stringify({
        type: "agent.state",
        seq: 11,
        id: "conn-1",
        scene: "HANG",
        state: "sent",
      })
    );
    await waitFor(() => deltas.length === 1);
    expect(store.getSnapshot().calls[0]?.state).toBe("sent");

    // Sequence gap (11 -> 15, missed 3) followed immediately by a late event on the SAME old socket.
    // Neither the gap frame nor any late event from the old socket may mutate cards before resync.
    oldSock.send(
      JSON.stringify({
        type: "agent.state",
        seq: 15,
        id: "conn-1",
        scene: "HANG",
        state: "speaking",
      })
    );
    oldSock.send(
      JSON.stringify({
        type: "agent.state",
        seq: 16,
        id: "conn-1",
        scene: "END",
        state: "ended",
        reason: "hangup",
      })
    );

    await waitFor(() => oldSocketClosed && statuses.includes("reconnecting"));
    expect(logs.some((l) => l.includes("3 missed upstream state update"))).toBe(true);
    // Before the reconnect timer fires, the old socket's late events changed nothing.
    expect(deltas).toHaveLength(1);
    expect(store.getSnapshot().calls[0]?.id).toBe("conn-1");
    expect(store.getSnapshot().calls[0]?.state).toBe("sent");
    expect(store.getSnapshot().recentEnded).toHaveLength(0);

    // Reconnect opens conn-2 and restores fresh snapshot at seq 20
    await waitFor(() => snapshots.length === 2);
    expect(upstream.connectionCount()).toBe(2);
    expect(snapshots[1]?.seq).toBe(20);
    expect(store.getSnapshot().calls[0]?.id).toBe("conn-2");

    // Subsequent contiguous update (seq 21) on the new socket works normally
    const newSock = upstream.activeSockets()[0]!;
    newSock.send(
      JSON.stringify({
        type: "agent.state",
        seq: 21,
        id: "conn-2",
        scene: "HANG",
        state: "listening",
      })
    );
    await waitFor(() => deltas.length === 2);
    expect(store.getSnapshot().calls[0]?.state).toBe("listening");
  });

  it("ignores a repeated or older seq", async () => {
    const upstream = await startMockUpstream();
    upstream.setSnapshotSeqProvider(() => 10);
    cleanups.push(() => upstream.close());
    const deltas: UpstreamAgentState[] = [];
    const snapshots: UpstreamSnapshot[] = [];
    const client = new UpstreamStateClient({
      url: upstream.url,
      token: VALID_TOKEN,
      onStatus: () => {},
      onSnapshot: (snap) => snapshots.push(snap),
      onAgentState: (ev) => deltas.push(ev),
    });
    cleanups.push(() => client.stop());
    client.start();
    await waitFor(() => snapshots.length === 1);

    const sock = upstream.activeSockets()[0]!;
    for (const seq of [9, 10, 11, 11, 12]) {
      sock.send(
        JSON.stringify({ type: "agent.state", seq, id: "conn-1", scene: "HANG", state: "sent" })
      );
    }
    await waitFor(() => deltas.some((ev) => ev.seq === 12));
    expect(deltas.map((ev) => ev.seq)).toEqual([11, 12]);
    expect(upstream.connectionCount()).toBe(1);
  });

  it("does not reconnect when stopped right after a seq gap", async () => {
    const upstream = await startMockUpstream();
    upstream.setSnapshotSeqProvider(() => 10);
    cleanups.push(() => upstream.close());
    const statuses: SourceStatus[] = [];
    const snapshots: UpstreamSnapshot[] = [];
    const client = new UpstreamStateClient({
      url: upstream.url,
      token: VALID_TOKEN,
      baseBackoffMs: 50,
      maxBackoffMs: 50,
      jitterRatio: 0,
      onStatus: (status) => statuses.push(status),
      onSnapshot: (snap) => snapshots.push(snap),
      onAgentState: () => {},
    });
    cleanups.push(() => client.stop());
    client.start();
    await waitFor(() => snapshots.length === 1);
    upstream.activeSockets()[0]!.send(
      JSON.stringify({ type: "agent.state", seq: 20, id: "conn-1", scene: "HANG", state: "sent" })
    );
    await waitFor(() => statuses.includes("reconnecting"));
    client.stop();
    await new Promise((resolve) => setTimeout(resolve, 200));
    expect(upstream.connectionCount()).toBe(1);
    expect(statuses.at(-1)).toBe("offline");
  });
});

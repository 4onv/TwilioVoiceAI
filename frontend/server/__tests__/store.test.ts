import { describe, expect, it } from "vitest";
import {
  MAX_RECENT_ENDED,
  MAX_TIMELINE_ENTRIES,
} from "@levi/shared/protocol";
import { envPath, parseConfig, validateUpstreamWsUrl } from "../config.js";
import path from "node:path";
import { BoothStore } from "../store.js";

describe("BoothStore", () => {
  it("reads the same frontend environment in source and compiled builds", () => {
    for (const dir of ["frontend/server", "frontend/server/dist"]) {
      expect(envPath(dir)).toBe(path.resolve("frontend/.env"));
    }
  });

  it("keeps the end reason in deltas, history and reconnect snapshots", () => {
    const store = new BoothStore("live");
    const event = { type: "agent.state", id: "test", scene: "END", reason: "expired" } as const;
    expect(store.applyAgentState({ ...event, state: "sent" })).not.toHaveProperty("reason");
    expect(store.applyAgentState({ ...event, state: "ended" }).reason).toBe("expired");
    const snapshot = store.applyUpstreamSnapshot([]);
    expect(snapshot.recentEnded[0]?.reason).toBe("expired");
    expect(snapshot.timeline.at(-1)?.reason).toBe("expired");
  });

  it("replaces active calls on upstream snapshot without inferring ended events or duplicating timeline", () => {
    const store = new BoothStore("live");
    store.applyAgentState(
      { type: "agent.state", id: "call-1", scene: "CHECK_IN", state: "thinking" },
      "2026-12-19T12:00:00.000Z"
    );
    store.applyAgentState(
      { type: "agent.state", id: "call-2", scene: "HANG", state: "sent" },
      "2026-12-19T12:00:01.000Z"
    );

    const snap = store.applyUpstreamSnapshot(
      [{ type: "agent.state", id: "call-2", scene: "HANG", state: "sent" }],
      "2026-12-19T12:00:05.000Z"
    );

    expect(snap.calls.map((c) => c.id)).toEqual(["call-2"]);
    // Preserved original receivedAt for unchanged active call
    expect(snap.calls[0]?.receivedAt).toBe("2026-12-19T12:00:01.000Z");
    // Missing call-1 is NOT inferred as ended
    expect(snap.recentEnded).toEqual([]);
    // Snapshot does NOT replay entries into timeline
    expect(snap.timeline).toHaveLength(2);
  });

  it("handles ended for unknown ID without creating an active call and deduplicates repeated ended events", () => {
    const store = new BoothStore("live");

    store.applyAgentState(
      { type: "agent.state", id: "ghost-1", scene: "END", state: "ended" },
      "2026-12-19T12:01:00.000Z"
    );
    expect(store.getSnapshot().calls).toEqual([]);
    expect(store.getSnapshot().recentEnded).toHaveLength(1);

    // Repeated ended for same ID updates timestamp without creating duplicate
    store.applyAgentState(
      { type: "agent.state", id: "ghost-1", scene: "END", state: "ended" },
      "2026-12-19T12:01:10.000Z"
    );
    const snap = store.getSnapshot();
    expect(snap.calls).toEqual([]);
    expect(snap.recentEnded).toHaveLength(1);
    expect(snap.recentEnded[0]?.receivedAt).toBe("2026-12-19T12:01:10.000Z");
  });

  it("enforces retention caps for recentEnded (5) and timeline (100)", () => {
    const store = new BoothStore("demo");

    for (let i = 0; i < 8; i++) {
      store.applyAgentState(
        { type: "agent.state", id: `ended-${i}`, scene: "END", state: "ended" },
        `2026-12-19T12:00:${String(i).padStart(2, "0")}.000Z`
      );
    }
    expect(store.getSnapshot().recentEnded).toHaveLength(MAX_RECENT_ENDED);
    expect(store.getSnapshot().recentEnded[0]?.id).toBe("ended-7");

    for (let i = 0; i < 120; i++) {
      store.applyAgentState(
        { type: "agent.state", id: "busy-call", scene: "HANG", state: "thinking" },
        "2026-12-19T12:05:00.000Z"
      );
    }
    expect(store.getSnapshot().timeline).toHaveLength(MAX_TIMELINE_ENTRIES);
  });

  it("clears all three collections on reset", () => {
    const store = new BoothStore("demo");
    store.applyAgentState({ type: "agent.state", id: "a", scene: "CHECK_IN", state: "sent" });
    store.applyAgentState({ type: "agent.state", id: "b", scene: "END", state: "ended" });

    const snap = store.reset();
    expect(snap.calls).toEqual([]);
    expect(snap.recentEnded).toEqual([]);
    expect(snap.timeline).toEqual([]);
  });
});

describe("parseConfig & URL validation", () => {
  it("defaults safely to demo mode on 127.0.0.1", () => {
    const cfg = parseConfig({});
    expect(cfg.mode).toBe("demo");
    expect(cfg.host).toBe("127.0.0.1");
    expect(cfg.port).toBe(3001);
  });

  it("rejects unknown BOOTH_MODE", () => {
    expect(() => parseConfig({ BOOTH_MODE: "staging" })).toThrow(/Invalid BOOTH_MODE/);
  });

  it("enforces ws:// loopback-only and 32+ char token in live mode", () => {
    expect(() => validateUpstreamWsUrl("ws://example.com/state")).toThrow(/loopback/);
    expect(validateUpstreamWsUrl("ws://127.0.0.1:8080/state")).toBe("ws://127.0.0.1:8080/state");
    expect(validateUpstreamWsUrl("wss://api.example.com/state")).toBe("wss://api.example.com/state");

    expect(() =>
      parseConfig({
        BOOTH_MODE: "live",
        STATE_WS_URL: "ws://127.0.0.1:8080/state",
        STATE_TOKEN: "too-short",
      })
    ).toThrow(/at least 32 characters/);

    const validLive = parseConfig({
      BOOTH_MODE: "live",
      STATE_WS_URL: "ws://127.0.0.1:8080/state",
      STATE_TOKEN: "x".repeat(32),
    });
    expect(validLive.mode).toBe("live");
  });
});

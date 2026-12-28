import { describe, expect, it } from "vitest";
import {
  AGENT_STATES,
  BoothSseEventSchema,
  DEMO_SCENARIOS,
  SCENES,
  STATE_LABELS,
  UpstreamMessageSchema,
  formatCallAlias,
} from "../protocol.js";
import {
  ACTIVE_CALL_SNAPSHOT,
  DISCONNECTED_DELTA_EVENT,
  DISCONNECTED_INITIAL_SNAPSHOT,
  EMPTY_DEMO_SNAPSHOT,
  EMPTY_LIVE_CONNECTING_SNAPSHOT,
  ENDED_DELTA_EVENT,
  RECENT_ENDED_SNAPSHOT,
  REMEMBERED_FOLLOW_UP_UPSTREAM_SEQUENCE,
  RESUMED_DELTA_EVENT,
  SKIPPED_SCENE_SNAPSHOT,
  SOURCE_RECONNECTING_EVENT,
  SPEAKING_DELTA_EVENT,
  UNKNOWN_ID_ENDED_EVENT,
  UPSTREAM_SNAPSHOT_FIXTURE,
} from "../fixtures.js";

describe("@levi/shared protocol & fixtures", () => {
  it("accepts known end reasons and omits unexpected text", () => {
    for (const reason of ["signoff", "expired", "hangup", "relay_error", "arbitrary text"]) {
      const parsed = UpstreamMessageSchema.parse({ ...ENDED_DELTA_EVENT, reason });
      expect(parsed.type === "agent.state" && parsed.reason)
        .toBe(reason === "arbitrary text" ? undefined : reason);
    }
  });

  it("defines labels for every agent state and matches backend enums", () => {
    expect(SCENES).toEqual(["OPEN", "CHECK_IN", "FOLLOW_UP", "HANG", "WIND_DOWN", "END"]);
    expect(AGENT_STATES).toEqual([
      "admitted",
      "thinking",
      "sent",
      "speaking",
      "listening",
      "disconnected",
      "resumed",
      "ended",
    ]);
    expect(DEMO_SCENARIOS).toHaveLength(5);
    for (const state of AGENT_STATES) {
      expect(STATE_LABELS[state]).toBeTruthy();
    }
  });

  it("validates all shared SSE fixtures", () => {
    const events = [
      EMPTY_DEMO_SNAPSHOT,
      EMPTY_LIVE_CONNECTING_SNAPSHOT,
      ACTIVE_CALL_SNAPSHOT,
      DISCONNECTED_INITIAL_SNAPSHOT,
      SKIPPED_SCENE_SNAPSHOT,
      RECENT_ENDED_SNAPSHOT,
      DISCONNECTED_DELTA_EVENT,
      SPEAKING_DELTA_EVENT,
      RESUMED_DELTA_EVENT,
      ENDED_DELTA_EVENT,
      UNKNOWN_ID_ENDED_EVENT,
      SOURCE_RECONNECTING_EVENT,
    ];
    for (const event of events) {
      expect(() => BoothSseEventSchema.parse(event)).not.toThrow();
    }
  });

  it("validates upstream fixtures and strips non-allowlisted PII fields", () => {
    expect(() => UpstreamMessageSchema.parse(UPSTREAM_SNAPSHOT_FIXTURE)).not.toThrow();
    for (const ev of REMEMBERED_FOLLOW_UP_UPSTREAM_SEQUENCE) {
      expect(() => UpstreamMessageSchema.parse(ev)).not.toThrow();
    }

    const parsed = UpstreamMessageSchema.parse({
      type: "agent.state",
      id: "6fd276fb973abe22",
      scene: "CHECK_IN",
      state: "thinking",
      phone: "+12025550111",
      transcript: "secret",
      callSid: "CA123",
    });

    expect(parsed).toEqual({
      type: "agent.state",
      id: "6fd276fb973abe22",
      scene: "CHECK_IN",
      state: "thinking",
    });
  });

  it("rejects unknown scenes or states", () => {
    expect(() =>
      UpstreamMessageSchema.parse({
        type: "agent.state",
        id: "abc123",
        scene: "INVALID",
        state: "thinking",
      })
    ).toThrow();
  });

  it("accepts optional non-negative integer seq and rejects invalid seq", () => {
    const snap = UpstreamMessageSchema.parse({
      type: "snapshot",
      seq: 0,
      calls: [],
    });
    expect(snap.type === "snapshot" && snap.seq).toBe(0);

    const delta = UpstreamMessageSchema.parse({
      type: "agent.state",
      seq: 14,
      id: "6fd276fb973abe22",
      scene: "HANG",
      state: "thinking",
    });
    expect(delta.type === "agent.state" && delta.seq).toBe(14);

    for (const badSeq of [-1, 1.5, "14"]) {
      expect(() =>
        UpstreamMessageSchema.parse({
          type: "agent.state",
          seq: badSeq,
          id: "6fd276fb973abe22",
          scene: "HANG",
          state: "thinking",
        })
      ).toThrow();
    }
  });

  it("formats short call aliases cleanly", () => {
    expect(formatCallAlias("6fd276fb973abe22")).toBe("CALL-6FD276");
  });
});

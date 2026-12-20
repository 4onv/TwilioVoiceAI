import type {
  AgentStateEvent,
  SnapshotEvent,
  SourceStatusEvent,
  UpstreamAgentState,
  UpstreamSnapshot,
} from "./protocol.js";

// ---------------------------------------------------------------------------
// Representative browser SSE snapshots
// ---------------------------------------------------------------------------

export const EMPTY_DEMO_SNAPSHOT: SnapshotEvent = {
  type: "snapshot",
  mode: "demo",
  sourceStatus: "simulated",
  calls: [],
  recentEnded: [],
  timeline: [],
};

export const EMPTY_LIVE_CONNECTING_SNAPSHOT: SnapshotEvent = {
  type: "snapshot",
  mode: "live",
  sourceStatus: "connecting",
  calls: [],
  recentEnded: [],
  timeline: [],
};

export const ACTIVE_CALL_SNAPSHOT: SnapshotEvent = {
  type: "snapshot",
  mode: "live",
  sourceStatus: "connected",
  calls: [
    {
      id: "6fd276fb973abe22",
      scene: "CHECK_IN",
      state: "sent",
      receivedAt: "2026-12-19T12:00:04.000Z",
    },
    {
      id: "9a1c42e811b0f4d1",
      scene: "FOLLOW_UP",
      state: "thinking",
      receivedAt: "2026-12-19T12:00:09.000Z",
    },
  ],
  recentEnded: [],
  timeline: [
    {
      id: "6fd276fb973abe22",
      scene: "CHECK_IN",
      state: "thinking",
      receivedAt: "2026-12-19T12:00:01.000Z",
    },
    {
      id: "6fd276fb973abe22",
      scene: "CHECK_IN",
      state: "sent",
      receivedAt: "2026-12-19T12:00:04.000Z",
    },
    {
      id: "9a1c42e811b0f4d1",
      scene: "FOLLOW_UP",
      state: "thinking",
      receivedAt: "2026-12-19T12:00:09.000Z",
    },
  ],
};

/**
 * Initial snapshot already containing a disconnected call:
 * UI should display "Awaiting update" rather than starting a fresh 12s countdown.
 */
export const DISCONNECTED_INITIAL_SNAPSHOT: SnapshotEvent = {
  type: "snapshot",
  mode: "live",
  sourceStatus: "connected",
  calls: [
    {
      id: "4c8e21a09f34b77c",
      scene: "HANG",
      state: "disconnected",
      receivedAt: "2026-12-19T12:02:00.000Z",
    },
  ],
  recentEnded: [],
  timeline: [
    {
      id: "4c8e21a09f34b77c",
      scene: "HANG",
      state: "disconnected",
      receivedAt: "2026-12-19T12:02:00.000Z",
    },
  ],
};

/**
 * Skipped-scene snapshot: caller jumped straight from OPEN to HANG (saved name only).
 */
export const SKIPPED_SCENE_SNAPSHOT: SnapshotEvent = {
  type: "snapshot",
  mode: "live",
  sourceStatus: "connected",
  calls: [
    {
      id: "7b3d10fe22c9a104",
      scene: "HANG",
      state: "listening",
      receivedAt: "2026-12-19T12:03:00.000Z",
    },
  ],
  recentEnded: [],
  timeline: [
    {
      id: "7b3d10fe22c9a104",
      scene: "HANG",
      state: "listening",
      receivedAt: "2026-12-19T12:03:00.000Z",
    },
  ],
};

export const RECENT_ENDED_SNAPSHOT: SnapshotEvent = {
  type: "snapshot",
  mode: "demo",
  sourceStatus: "simulated",
  calls: [],
  recentEnded: [
    {
      id: "b2049f11a67c3310",
      scene: "END",
      state: "ended",
      receivedAt: "2026-12-19T12:05:30.000Z",
    },
    {
      id: "6fd276fb973abe22",
      scene: "END",
      state: "ended",
      receivedAt: "2026-12-19T12:04:12.000Z",
    },
  ],
  timeline: [
    {
      id: "6fd276fb973abe22",
      scene: "CHECK_IN",
      state: "sent",
      receivedAt: "2026-12-19T12:03:40.000Z",
    },
    {
      id: "6fd276fb973abe22",
      scene: "END",
      state: "ended",
      receivedAt: "2026-12-19T12:04:12.000Z",
    },
    {
      id: "b2049f11a67c3310",
      scene: "FOLLOW_UP",
      state: "sent",
      receivedAt: "2026-12-19T12:04:50.000Z",
    },
    {
      id: "b2049f11a67c3310",
      scene: "END",
      state: "ended",
      receivedAt: "2026-12-19T12:05:30.000Z",
    },
  ],
};

// ---------------------------------------------------------------------------
// Representative incremental SSE delta events
// ---------------------------------------------------------------------------

export const SPEAKING_DELTA_EVENT: AgentStateEvent = {
  type: "agent.state",
  id: "6fd276fb973abe22",
  scene: "CHECK_IN",
  state: "speaking",
  receivedAt: "2026-12-19T12:00:05.000Z",
};

export const DISCONNECTED_DELTA_EVENT: AgentStateEvent = {
  type: "agent.state",
  id: "6fd276fb973abe22",
  scene: "HANG",
  state: "disconnected",
  receivedAt: "2026-12-19T12:01:00.000Z",
};

export const RESUMED_DELTA_EVENT: AgentStateEvent = {
  type: "agent.state",
  id: "6fd276fb973abe22",
  scene: "HANG",
  state: "resumed",
  receivedAt: "2026-12-19T12:01:05.000Z",
};

export const ENDED_DELTA_EVENT: AgentStateEvent = {
  type: "agent.state",
  id: "6fd276fb973abe22",
  scene: "END",
  state: "ended",
  receivedAt: "2026-12-19T12:01:40.000Z",
};

export const UNKNOWN_ID_ENDED_EVENT: AgentStateEvent = {
  type: "agent.state",
  id: "ffffffff00000001",
  scene: "END",
  state: "ended",
  receivedAt: "2026-12-19T12:01:45.000Z",
};

export const SOURCE_RECONNECTING_EVENT: SourceStatusEvent = {
  type: "source.status",
  sourceStatus: "reconnecting",
};

// ---------------------------------------------------------------------------
// Representative upstream FastAPI (/state) payloads
// ---------------------------------------------------------------------------

export const UPSTREAM_SNAPSHOT_FIXTURE: UpstreamSnapshot = {
  type: "snapshot",
  calls: [
    {
      type: "agent.state",
      id: "6fd276fb973abe22",
      scene: "CHECK_IN",
      state: "thinking",
    },
  ],
};

export const REMEMBERED_FOLLOW_UP_UPSTREAM_SEQUENCE: UpstreamAgentState[] = [
  // First call: new caller checks in, consents to save topic, hangs up
  { type: "agent.state", id: "11aa22bb33cc44dd", scene: "CHECK_IN", state: "thinking" },
  { type: "agent.state", id: "11aa22bb33cc44dd", scene: "CHECK_IN", state: "sent" },
  { type: "agent.state", id: "11aa22bb33cc44dd", scene: "HANG", state: "thinking" },
  { type: "agent.state", id: "11aa22bb33cc44dd", scene: "HANG", state: "sent" },
  { type: "agent.state", id: "11aa22bb33cc44dd", scene: "END", state: "sent" },
  { type: "agent.state", id: "11aa22bb33cc44dd", scene: "END", state: "ended" },
  // Second call: distinct random call ID enters FOLLOW_UP directly
  { type: "agent.state", id: "55ee66ff77aa88bb", scene: "FOLLOW_UP", state: "thinking" },
  { type: "agent.state", id: "55ee66ff77aa88bb", scene: "FOLLOW_UP", state: "sent" },
  { type: "agent.state", id: "55ee66ff77aa88bb", scene: "HANG", state: "thinking" },
  { type: "agent.state", id: "55ee66ff77aa88bb", scene: "HANG", state: "sent" },
  { type: "agent.state", id: "55ee66ff77aa88bb", scene: "WIND_DOWN", state: "sent" },
  { type: "agent.state", id: "55ee66ff77aa88bb", scene: "END", state: "ended" },
];

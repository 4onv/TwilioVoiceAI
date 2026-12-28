import { z } from "zod";

// ---------------------------------------------------------------------------
// Core domain enums matching levi/director.py and levi/server.py (f384400)
// ---------------------------------------------------------------------------

export const SCENES = [
  "OPEN",
  "CHECK_IN",
  "FOLLOW_UP",
  "HANG",
  "WIND_DOWN",
  "END",
] as const;
export type Scene = (typeof SCENES)[number];
export const SceneSchema = z.enum(SCENES);

export const AGENT_STATES = [
  "admitted",
  "thinking",
  "sent",
  "speaking",
  "listening",
  "disconnected",
  "resumed",
  "ended",
] as const;
export type AgentState = (typeof AGENT_STATES)[number];
export const AgentStateSchema = z.enum(AGENT_STATES);

export const BOOTH_MODES = ["demo", "live"] as const;
export type BoothMode = (typeof BOOTH_MODES)[number];
export const BoothModeSchema = z.enum(BOOTH_MODES);

export const SOURCE_STATUSES = [
  "simulated",
  "connecting",
  "connected",
  "reconnecting",
  "offline",
  "auth_error",
] as const;
export type SourceStatus = (typeof SOURCE_STATUSES)[number];
export const SourceStatusSchema = z.enum(SOURCE_STATUSES);

export const DEMO_SCENARIOS = [
  "remembered_follow_up",
  "happy_path",
  "barge_in",
  "reconnect_recovery",
  "concurrent_calls",
] as const;
export type DemoScenarioName = (typeof DEMO_SCENARIOS)[number];
export const DemoScenarioNameSchema = z.enum(DEMO_SCENARIOS);

// ---------------------------------------------------------------------------
// Shared retention, timing and presentation constants
// ---------------------------------------------------------------------------

export const MAX_RECENT_ENDED = 5;
export const MAX_TIMELINE_ENTRIES = 100;
export const SSE_HEARTBEAT_MS = 15_000;
export const DISCONNECT_ESTIMATE_SECONDS = 12;
export const MIN_STATE_TOKEN_LENGTH = 32;

export const STATE_LABELS: Record<AgentState, string> = {
  admitted: "Connecting",
  thinking: "Thinking",
  sent: "Relay sent",
  speaking: "Speaking",
  listening: "Listening",
  disconnected: "Reconnecting",
  resumed: "Reconnected",
  ended: "Call ended",
};

export const DEMO_SCENARIO_META: Record<
  DemoScenarioName,
  { title: string; summary: string }
> = {
  remembered_follow_up: {
    title: "Remembered Follow-Up",
    summary:
      "Lead demo: first call enters CHECK_IN, hangs up, and a second call enters FOLLOW_UP.",
  },
  happy_path: {
    title: "Happy Path",
    summary: "A new caller flows through CHECK_IN, HANG, WIND_DOWN and sign-off.",
  },
  barge_in: {
    title: "Barge-In Interrupt",
    summary: "Caller interrupts mid-reply, triggering listening before the next turn.",
  },
  reconnect_recovery: {
    title: "Reconnect Recovery",
    summary: "Relay drops mid-call (12s window) and resumes with the same call ID.",
  },
  concurrent_calls: {
    title: "Concurrent Calls",
    summary: "Two interleaved calls stay independent as selection changes or one ends.",
  },
};

export function formatCallAlias(id: string): string {
  const clean = id.replace(/[^a-zA-Z0-9]/g, "").slice(0, 6).toUpperCase();
  return clean ? `CALL-${clean}` : "CALL-UNKNOWN";
}

// ---------------------------------------------------------------------------
// Upstream contract: FastAPI (/state) -> BFF
// Unknown fields are stripped automatically by Zod object parsing.
// ---------------------------------------------------------------------------

const CallIdSchema = z.string().trim().min(1).max(64);
const IsoTimestampSchema = z.string().datetime({ offset: true });
const SeqSchema = z.number().int().nonnegative();
const EndReasonSchema = z.enum(["signoff", "hangup", "expired", "relay_error"]);
const reasonLabels: Record<z.infer<typeof EndReasonSchema>, string> = {
  signoff: "Signed off",
  hangup: "Hangup",
  expired: "Timed out",
  relay_error: "Relay error",
};

export function callStatus(call: CallRecord): string {
  return call.state === "ended" && call.reason
    ? reasonLabels[call.reason]
    : STATE_LABELS[call.state];
}

export const UpstreamAgentStateSchema = z.object({
  type: z.literal("agent.state"),
  seq: SeqSchema.optional(),
  id: CallIdSchema,
  scene: SceneSchema,
  state: AgentStateSchema,
  // Keep legacy events usable and discard unrecognized provider text.
  reason: EndReasonSchema.optional().catch(undefined),
});
export type UpstreamAgentState = z.infer<typeof UpstreamAgentStateSchema>;

export const UpstreamSnapshotSchema = z.object({
  type: z.literal("snapshot"),
  seq: SeqSchema.optional(),
  calls: z.array(UpstreamAgentStateSchema),
});
export type UpstreamSnapshot = z.infer<typeof UpstreamSnapshotSchema>;

export const UpstreamMessageSchema = z.discriminatedUnion("type", [
  UpstreamSnapshotSchema,
  UpstreamAgentStateSchema,
]);
export type UpstreamMessage = z.infer<typeof UpstreamMessageSchema>;

// ---------------------------------------------------------------------------
// Downstream SSE contract: BFF (/events) -> Browser
// Named SSE event matches the JSON payload `type`.
// ---------------------------------------------------------------------------

export const CallRecordSchema = z.object({
  id: CallIdSchema,
  scene: SceneSchema,
  state: AgentStateSchema,
  reason: EndReasonSchema.optional(),
  receivedAt: IsoTimestampSchema,
});
export type CallRecord = z.infer<typeof CallRecordSchema>;

export const TimelineEntrySchema = CallRecordSchema;
export type TimelineEntry = z.infer<typeof TimelineEntrySchema>;

export const SnapshotEventSchema = z.object({
  type: z.literal("snapshot"),
  mode: BoothModeSchema,
  sourceStatus: SourceStatusSchema,
  calls: z.array(CallRecordSchema),
  recentEnded: z.array(CallRecordSchema),
  timeline: z.array(TimelineEntrySchema),
});
export type SnapshotEvent = z.infer<typeof SnapshotEventSchema>;

export const AgentStateEventSchema = CallRecordSchema.extend({
  type: z.literal("agent.state"),
});
export type AgentStateEvent = z.infer<typeof AgentStateEventSchema>;

export const SourceStatusEventSchema = z.object({
  type: z.literal("source.status"),
  sourceStatus: SourceStatusSchema,
});
export type SourceStatusEvent = z.infer<typeof SourceStatusEventSchema>;

export const BoothSseEventSchema = z.discriminatedUnion("type", [
  SnapshotEventSchema,
  AgentStateEventSchema,
  SourceStatusEventSchema,
]);
export type BoothSseEvent = z.infer<typeof BoothSseEventSchema>;
export type BoothSseEventType = BoothSseEvent["type"];

// ---------------------------------------------------------------------------
// BFF HTTP endpoint contracts & error codes
// ---------------------------------------------------------------------------

export const API_ERROR_CODES = [
  "INVALID_HOST",
  "INVALID_ORIGIN",
  "MODE_DISABLED",
  "INVALID_SCENARIO",
  "RATE_LIMITED",
  "UPSTREAM_UNAVAILABLE",
  "INTERNAL_ERROR",
] as const;
export type ApiErrorCode = (typeof API_ERROR_CODES)[number];
export const ApiErrorCodeSchema = z.enum(API_ERROR_CODES);

export const ApiErrorResponseSchema = z.object({
  error: z.object({
    code: ApiErrorCodeSchema,
    message: z.string().min(1),
  }),
});
export type ApiErrorResponse = z.infer<typeof ApiErrorResponseSchema>;

export const HealthResponseSchema = z.object({
  status: z.literal("ok"),
  mode: BoothModeSchema,
  ready: z.boolean(),
});
export type HealthResponse = z.infer<typeof HealthResponseSchema>;

export const DemoScenarioResponseSchema = z.object({
  ok: z.literal(true),
  scenario: DemoScenarioNameSchema,
});
export type DemoScenarioResponse = z.infer<typeof DemoScenarioResponseSchema>;

export const DemoResetResponseSchema = z.object({
  ok: z.literal(true),
});
export type DemoResetResponse = z.infer<typeof DemoResetResponseSchema>;

export const ResyncResponseSchema = z.object({
  ok: z.literal(true),
  sourceStatus: SourceStatusSchema,
});
export type ResyncResponse = z.infer<typeof ResyncResponseSchema>;

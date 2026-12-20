import {
  AgentStateEvent,
  BoothMode,
  CallRecord,
  MAX_RECENT_ENDED,
  MAX_TIMELINE_ENTRIES,
  SnapshotEvent,
  SourceStatus,
  TimelineEntry,
  UpstreamAgentState,
} from "@levi/shared/protocol";

export interface StoreState {
  mode: BoothMode;
  sourceStatus: SourceStatus;
  activeCalls: Map<string, CallRecord>;
  recentEnded: CallRecord[];
  timeline: TimelineEntry[];
}

export class BoothStore {
  private readonly mode: BoothMode;
  private sourceStatus: SourceStatus;
  private activeCalls = new Map<string, CallRecord>();
  private recentEnded: CallRecord[] = [];
  private timeline: TimelineEntry[] = [];

  constructor(mode: BoothMode, initialStatus?: SourceStatus) {
    this.mode = mode;
    this.sourceStatus = initialStatus ?? (mode === "demo" ? "simulated" : "connecting");
  }

  getMode(): BoothMode {
    return this.mode;
  }

  getSourceStatus(): SourceStatus {
    return this.sourceStatus;
  }

  setSourceStatus(status: SourceStatus): boolean {
    if (this.sourceStatus === status) {
      return false;
    }
    this.sourceStatus = status;
    return true;
  }

  /**
   * Replace the entire active call map from an upstream snapshot.
   * Preserves bounded recentEnded and timeline history.
   * Never infers an ended event from missing IDs and never replays snapshot entries into timeline.
   */
  applyUpstreamSnapshot(calls: UpstreamAgentState[], receivedAt: string = new Date().toISOString()): SnapshotEvent {
    const nextActive = new Map<string, CallRecord>();
    for (const item of calls) {
      if (item.state === "ended") {
        continue;
      }
      const existing = this.activeCalls.get(item.id);
      const unchanged =
        existing &&
        existing.scene === item.scene &&
        existing.state === item.state;

      nextActive.set(item.id, {
        id: item.id,
        scene: item.scene,
        state: item.state,
        receivedAt: unchanged ? existing.receivedAt : receivedAt,
      });
    }
    this.activeCalls = nextActive;
    return this.getSnapshot();
  }

  /**
   * Apply a single agent.state delta event.
   * - Appends to bounded timeline (max 100 entries).
   * - On "ended": immediately removes from activeCalls without creating a ghost entry
   *   for unknown IDs, and upserts into bounded recentEnded (max 5 distinct IDs, newest first).
   */
  applyAgentState(
    incoming: UpstreamAgentState,
    receivedAt: string = new Date().toISOString()
  ): AgentStateEvent {
    const record: CallRecord = {
      id: incoming.id,
      scene: incoming.scene,
      state: incoming.state,
      ...(incoming.state === "ended" && incoming.reason ? { reason: incoming.reason } : {}),
      receivedAt,
    };

    this.timeline.push(record);
    if (this.timeline.length > MAX_TIMELINE_ENTRIES) {
      this.timeline.splice(0, this.timeline.length - MAX_TIMELINE_ENTRIES);
    }

    if (incoming.state === "ended") {
      this.activeCalls.delete(incoming.id);
      this.recentEnded = [
        record,
        ...this.recentEnded.filter((item) => item.id !== incoming.id),
      ].slice(0, MAX_RECENT_ENDED);
    } else {
      this.activeCalls.set(incoming.id, record);
    }

    return {
      type: "agent.state",
      ...record,
    };
  }

  /**
   * Clear all three collections (active calls, recentEnded, timeline).
   */
  reset(): SnapshotEvent {
    this.activeCalls.clear();
    this.recentEnded = [];
    this.timeline = [];
    return this.getSnapshot();
  }

  getSnapshot(): SnapshotEvent {
    return {
      type: "snapshot",
      mode: this.mode,
      sourceStatus: this.sourceStatus,
      calls: Array.from(this.activeCalls.values()),
      recentEnded: [...this.recentEnded],
      timeline: [...this.timeline],
    };
  }
}

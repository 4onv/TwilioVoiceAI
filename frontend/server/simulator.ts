import {
  DemoScenarioName,
  UpstreamAgentState,
} from "@levi/shared/protocol";

export interface ScriptStep {
  atMs: number;
  event: UpstreamAgentState;
}

const SCENARIO_SCRIPTS: Record<DemoScenarioName, ScriptStep[]> = {
  remembered_follow_up: [
    // First call: new caller checks in, consents to save topic, hangs up
    { atMs: 150, event: { type: "agent.state", id: "11aa22bb33cc44dd", scene: "OPEN", state: "admitted" } },
    { atMs: 500, event: { type: "agent.state", id: "11aa22bb33cc44dd", scene: "CHECK_IN", state: "thinking" } },
    { atMs: 1300, event: { type: "agent.state", id: "11aa22bb33cc44dd", scene: "CHECK_IN", state: "sent" } },
    { atMs: 1600, event: { type: "agent.state", id: "11aa22bb33cc44dd", scene: "CHECK_IN", state: "speaking" } },
    { atMs: 2200, event: { type: "agent.state", id: "11aa22bb33cc44dd", scene: "CHECK_IN", state: "listening" } },
    { atMs: 2600, event: { type: "agent.state", id: "11aa22bb33cc44dd", scene: "HANG", state: "thinking" } },
    { atMs: 3500, event: { type: "agent.state", id: "11aa22bb33cc44dd", scene: "HANG", state: "sent" } },
    { atMs: 3800, event: { type: "agent.state", id: "11aa22bb33cc44dd", scene: "HANG", state: "speaking" } },
    { atMs: 4700, event: { type: "agent.state", id: "11aa22bb33cc44dd", scene: "END", state: "sent" } },
    { atMs: 5400, event: { type: "agent.state", id: "11aa22bb33cc44dd", scene: "END", state: "ended", reason: "hangup" } },
    // Second call: distinct call ID enters FOLLOW_UP directly
    { atMs: 6800, event: { type: "agent.state", id: "55ee66ff77aa88bb", scene: "OPEN", state: "admitted" } },
    { atMs: 7200, event: { type: "agent.state", id: "55ee66ff77aa88bb", scene: "FOLLOW_UP", state: "thinking" } },
    { atMs: 8100, event: { type: "agent.state", id: "55ee66ff77aa88bb", scene: "FOLLOW_UP", state: "sent" } },
    { atMs: 8400, event: { type: "agent.state", id: "55ee66ff77aa88bb", scene: "FOLLOW_UP", state: "speaking" } },
    { atMs: 9100, event: { type: "agent.state", id: "55ee66ff77aa88bb", scene: "FOLLOW_UP", state: "listening" } },
    { atMs: 9600, event: { type: "agent.state", id: "55ee66ff77aa88bb", scene: "HANG", state: "thinking" } },
    { atMs: 10500, event: { type: "agent.state", id: "55ee66ff77aa88bb", scene: "HANG", state: "sent" } },
    { atMs: 11800, event: { type: "agent.state", id: "55ee66ff77aa88bb", scene: "WIND_DOWN", state: "sent" } },
    { atMs: 12900, event: { type: "agent.state", id: "55ee66ff77aa88bb", scene: "END", state: "sent" } },
    { atMs: 13600, event: { type: "agent.state", id: "55ee66ff77aa88bb", scene: "END", state: "ended", reason: "signoff" } },
  ],
  happy_path: [
    { atMs: 150, event: { type: "agent.state", id: "22bb33cc44dd55ee", scene: "OPEN", state: "admitted" } },
    { atMs: 550, event: { type: "agent.state", id: "22bb33cc44dd55ee", scene: "CHECK_IN", state: "thinking" } },
    { atMs: 1400, event: { type: "agent.state", id: "22bb33cc44dd55ee", scene: "CHECK_IN", state: "sent" } },
    { atMs: 2800, event: { type: "agent.state", id: "22bb33cc44dd55ee", scene: "HANG", state: "thinking" } },
    { atMs: 3700, event: { type: "agent.state", id: "22bb33cc44dd55ee", scene: "HANG", state: "sent" } },
    { atMs: 5100, event: { type: "agent.state", id: "22bb33cc44dd55ee", scene: "WIND_DOWN", state: "thinking" } },
    { atMs: 5900, event: { type: "agent.state", id: "22bb33cc44dd55ee", scene: "WIND_DOWN", state: "sent" } },
    { atMs: 7100, event: { type: "agent.state", id: "22bb33cc44dd55ee", scene: "END", state: "sent" } },
    { atMs: 7800, event: { type: "agent.state", id: "22bb33cc44dd55ee", scene: "END", state: "ended" } },
  ],
  barge_in: [
    { atMs: 150, event: { type: "agent.state", id: "33cc44dd55ee66ff", scene: "CHECK_IN", state: "thinking" } },
    { atMs: 900, event: { type: "agent.state", id: "33cc44dd55ee66ff", scene: "CHECK_IN", state: "sent" } },
    { atMs: 2100, event: { type: "agent.state", id: "33cc44dd55ee66ff", scene: "HANG", state: "thinking" } },
    { atMs: 2900, event: { type: "agent.state", id: "33cc44dd55ee66ff", scene: "HANG", state: "sent" } },
    { atMs: 3150, event: { type: "agent.state", id: "33cc44dd55ee66ff", scene: "HANG", state: "speaking" } },
    // Caller interrupts Levi mid-speech
    { atMs: 3600, event: { type: "agent.state", id: "33cc44dd55ee66ff", scene: "HANG", state: "listening" } },
    { atMs: 4600, event: { type: "agent.state", id: "33cc44dd55ee66ff", scene: "HANG", state: "thinking" } },
    { atMs: 5500, event: { type: "agent.state", id: "33cc44dd55ee66ff", scene: "HANG", state: "sent" } },
    { atMs: 6800, event: { type: "agent.state", id: "33cc44dd55ee66ff", scene: "END", state: "sent" } },
    { atMs: 7500, event: { type: "agent.state", id: "33cc44dd55ee66ff", scene: "END", state: "ended" } },
  ],
  reconnect_recovery: [
    { atMs: 150, event: { type: "agent.state", id: "44dd55ee66ff77aa", scene: "CHECK_IN", state: "thinking" } },
    { atMs: 900, event: { type: "agent.state", id: "44dd55ee66ff77aa", scene: "CHECK_IN", state: "sent" } },
    { atMs: 2100, event: { type: "agent.state", id: "44dd55ee66ff77aa", scene: "HANG", state: "sent" } },
    // Relay socket drops; 12s estimated countdown begins
    { atMs: 3000, event: { type: "agent.state", id: "44dd55ee66ff77aa", scene: "HANG", state: "disconnected" } },
    // Same call ID resumes inside the 12s window
    { atMs: 7000, event: { type: "agent.state", id: "44dd55ee66ff77aa", scene: "HANG", state: "resumed" } },
    { atMs: 7900, event: { type: "agent.state", id: "44dd55ee66ff77aa", scene: "HANG", state: "thinking" } },
    { atMs: 8800, event: { type: "agent.state", id: "44dd55ee66ff77aa", scene: "HANG", state: "sent" } },
    { atMs: 10100, event: { type: "agent.state", id: "44dd55ee66ff77aa", scene: "END", state: "sent" } },
    { atMs: 10800, event: { type: "agent.state", id: "44dd55ee66ff77aa", scene: "END", state: "ended" } },
  ],
  concurrent_calls: [
    { atMs: 150, event: { type: "agent.state", id: "aa11bb22cc33dd44", scene: "CHECK_IN", state: "thinking" } },
    { atMs: 700, event: { type: "agent.state", id: "aa11bb22cc33dd44", scene: "CHECK_IN", state: "sent" } },
    // Second distinct call joins while first is active
    { atMs: 1400, event: { type: "agent.state", id: "ee55ff66aa77bb88", scene: "FOLLOW_UP", state: "thinking" } },
    { atMs: 2100, event: { type: "agent.state", id: "aa11bb22cc33dd44", scene: "HANG", state: "thinking" } },
    { atMs: 2600, event: { type: "agent.state", id: "ee55ff66aa77bb88", scene: "FOLLOW_UP", state: "sent" } },
    { atMs: 3200, event: { type: "agent.state", id: "aa11bb22cc33dd44", scene: "HANG", state: "sent" } },
    { atMs: 4100, event: { type: "agent.state", id: "ee55ff66aa77bb88", scene: "HANG", state: "listening" } },
    // First call ends; second continues independently
    { atMs: 4900, event: { type: "agent.state", id: "aa11bb22cc33dd44", scene: "END", state: "sent" } },
    { atMs: 5500, event: { type: "agent.state", id: "aa11bb22cc33dd44", scene: "END", state: "ended" } },
    { atMs: 6300, event: { type: "agent.state", id: "ee55ff66aa77bb88", scene: "HANG", state: "thinking" } },
    { atMs: 7100, event: { type: "agent.state", id: "ee55ff66aa77bb88", scene: "WIND_DOWN", state: "sent" } },
    { atMs: 8200, event: { type: "agent.state", id: "ee55ff66aa77bb88", scene: "END", state: "sent" } },
    { atMs: 8900, event: { type: "agent.state", id: "ee55ff66aa77bb88", scene: "END", state: "ended" } },
  ],
};

export function getScenarioScript(scenario: DemoScenarioName): readonly ScriptStep[] {
  return SCENARIO_SCRIPTS[scenario];
}

export interface DemoSimulatorOptions {
  speedScale?: number;
  onReset: () => void;
  onEmit: (event: UpstreamAgentState) => void;
}

/**
 * Shared deterministic Demo simulator.
 * Starting a scenario or resetting immediately cancels all pending timers.
 */
export class DemoSimulator {
  private readonly speedScale: number;
  private readonly onReset: () => void;
  private readonly onEmit: (event: UpstreamAgentState) => void;
  private timers: Set<NodeJS.Timeout> = new Set();
  private runId = 0;

  constructor(options: DemoSimulatorOptions) {
    this.speedScale = options.speedScale ?? 1;
    this.onReset = options.onReset;
    this.onEmit = options.onEmit;
  }

  start(scenario: DemoScenarioName): void {
    this.cancelAll();
    const currentRun = ++this.runId;
    this.onReset();

    const script = SCENARIO_SCRIPTS[scenario];
    for (const step of script) {
      const delay = Math.max(0, Math.round(step.atMs * this.speedScale));
      const timer = setTimeout(() => {
        this.timers.delete(timer);
        if (currentRun !== this.runId) {
          return;
        }
        this.onEmit(step.event);
      }, delay);
      this.timers.add(timer);
    }
  }

  reset(): void {
    this.cancelAll();
    this.runId += 1;
    this.onReset();
  }

  stop(): void {
    this.cancelAll();
    this.runId += 1;
  }

  getPendingCount(): number {
    return this.timers.size;
  }

  private cancelAll(): void {
    for (const timer of this.timers) {
      clearTimeout(timer);
    }
    this.timers.clear();
  }
}

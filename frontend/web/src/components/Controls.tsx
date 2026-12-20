import { useEffect, useRef, useState } from "react";
import { AudioLines, CircleCheck, History, Link2, PhoneIncoming, PhoneCall, Play,
  RefreshCw, RotateCcw, SlidersHorizontal, Users } from "lucide-react";
import {
  DEMO_SCENARIOS, DEMO_SCENARIO_META, DemoScenarioResponseSchema, DemoResetResponseSchema,
  ResyncResponseSchema, type BoothMode, type DemoScenarioName,
} from "@levi/shared/protocol";

const icons = [History, PhoneCall, AudioLines, Link2, Users];

export function Controls({ mode, ready }: { mode?: BoothMode; ready: boolean }) {
  const [scenario, choose] = useState<DemoScenarioName>(DEMO_SCENARIOS[0]);
  const [error, setError] = useState("");
  const [pending, setPending] = useState(false);
  const request = useRef<AbortController | null>(null);
  useEffect(() => () => request.current?.abort(), []);

  async function run(action: "scenario" | "reset" | "resync") {
    const url = action === "scenario" ? "/api/demo/scenario/" + scenario
      : action === "reset" ? "/api/demo/reset" : "/api/resync";
    const schema = action === "scenario" ? DemoScenarioResponseSchema
      : action === "reset" ? DemoResetResponseSchema : ResyncResponseSchema;
    const controller = new AbortController();
    request.current = controller;
    const timeout = window.setTimeout(() => controller.abort(), 15000);
    setPending(true);
    setError("");
    try {
      const response = await fetch(url, { method: "POST", signal: controller.signal });
      if (response.status === 429) {
        setError("Please wait a moment before retrying.");
      } else if (!response.ok || !schema.safeParse(await response.json()).success) {
        setError("Request failed. Check the service and retry.");
      }
    } catch {
      setError("Service unavailable. Please retry.");
    } finally {
      window.clearTimeout(timeout);
      setPending(false);
    }
  }

  const disabled = !ready || pending;
  return <section className="panel controls">
    <h2><SlidersHorizontal />{mode === "demo" ? "Demo scenarios" : "Source controls"}</h2>
    {mode === "demo" ? <>
      <div className="options" role="group" aria-label="Demo scenarios">
        {DEMO_SCENARIOS.map((name, index) => {
          const Icon = icons[index] ?? PhoneIncoming;
          return <button key={name} aria-pressed={scenario === name} onClick={() => choose(name)}>
            <Icon size={17} />{DEMO_SCENARIO_META[name].title}
            {scenario === name && <CircleCheck size={15} className="ml-auto" />}
          </button>;
        })}
      </div>
      <p className="description">{scenario === "remembered_follow_up"
        ? "A caller agrees to save a topic. On the second call, Levi follows up."
        : DEMO_SCENARIO_META[scenario].summary}</p>
      <div className="actions flex gap-2">
        <button className="primary flex-1" disabled={disabled} onClick={() => run("scenario")}>
          <Play size={16} fill="currentColor" />Run scenario
        </button>
        <button className="reset" aria-label="Reset demo" title="Reset demo for all tabs"
          disabled={disabled} onClick={() => run("reset")}><RotateCcw size={17} /></button>
      </div>
    </> : mode === "live" ? <div className="live-controls">
      <div className="live-label flex items-center gap-2"><PhoneIncoming size={18} />Live source</div>
      <p>Reconnect to the source to refresh all active calls. This affects every local tab.</p>
      <button className="primary w-full" disabled={disabled} onClick={() => run("resync")}>
        <RefreshCw size={16} />{pending ? "Resyncing…" : "Resync"}
      </button>
    </div> : <p className="description">Waiting for the stream to identify the source.</p>}
    {error && <p className="error" role="alert">{error}</p>}
  </section>;
}


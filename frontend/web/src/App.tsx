import { useEffect, useState } from "react";
import { AlertTriangle } from "lucide-react";
import { useBoothStream } from "./hooks/useBoothStream";
import { TopStatusBar } from "./components/TopStatusBar";
import { Controls } from "./components/Controls";
import { CallList } from "./components/CallList";
import { OnAirOrb } from "./components/OnAirOrb";
import { ScenePipeline } from "./components/ScenePipeline";
import { EventTimeline } from "./components/EventTimeline";

export function App() {
  const monitor = useBoothStream();
  const { data, deadlines, stream } = monitor;
  const [selectedId, select] = useState<string>();
  const active = data?.calls ?? [];
  const recent = data?.recentEnded ?? [];
  const selected = [...active, ...recent].find(call => call.id === selectedId);
  // Follow active calls automatically unless the operator explicitly inspects a record.
  const call = selected ?? active[0] ?? recent[0];
  useEffect(() => {
    if (!selected) select(undefined);
  }, [selected]);

  const stale = stream !== "connected" || (data?.mode === "live" && data.sourceStatus !== "connected");
  const warning = stream === "offline" ? "Stream unavailable. Retrying automatically."
    : data?.sourceStatus === "auth_error" ? "Source authorization failed. Check the service configuration."
    : stale && data ? "Waiting for a fresh snapshot from the source." : null;

  return <>
    <TopStatusBar monitor={monitor} />
    <main className="shell">
      {warning && <div role="status" className="warning flex items-center gap-2">
        <AlertTriangle size={16} />{warning} {call && "Showing last known data."}
      </div>}
      <div className="console">
        <Controls key={data?.mode} mode={data?.mode} ready={stream === "connected"} />
        <section className="panel monitor" aria-label="Studio monitor">
          <OnAirOrb call={call} stale={stale} mode={data?.mode}
            deadline={call && !stale ? deadlines.get(call.id) : undefined} />
          <ScenePipeline scene={call?.scene} />
        </section>
        <CallList active={active} recent={recent} selectedId={call?.id} onSelect={select} />
      </div>
      <EventTimeline entries={data?.timeline ?? []} selectedId={call?.id} />
    </main>
  </>;
}

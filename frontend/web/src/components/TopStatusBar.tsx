import { Radio } from "lucide-react";
import type { Monitor } from "../hooks/useBoothStream";

export function TopStatusBar({ monitor: { data, stream } }: { monitor: Monitor }) {
  const source = stream === "connected" ? data?.sourceStatus : undefined;
  return <header>
    <div className="shell bar flex items-center">
      <img src="/booth.svg" alt="" width="34" height="34" />
      <h1>The Booth</h1>
      <span className="brand">Levi Voice AI</span>
      <div className="connections flex items-center">
        <span><i className="dot" data-ok={stream === "connected"} />Stream <b>{stream}</b></span>
        <span><i className="dot" data-ok={source === "simulated" || source === "connected"} />
          Source <b>{source?.replace("_", " ") ?? "unknown"}</b></span>
      </div>
      <span className="mode micro flex items-center gap-2"><Radio size={15} />
        {data ? data.mode + " mode" : "Standby"}
      </span>
    </div>
  </header>;
}

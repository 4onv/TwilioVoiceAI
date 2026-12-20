import { memo, useEffect, useState } from "react";
import { Radio, ScanLine } from "lucide-react";
import { formatCallAlias, STATE_LABELS, type BoothMode, type CallRecord } from "@levi/shared/protocol";

// Project a rippled sphere as a set of fine rings. This is decorative geometry,
// independent of voice data and playback timing.
const Orb = memo(function Orb() {
  const threads = Array.from({ length: 76 }, (_, i) => {
    const latitude = (i / 75 - 0.5) * Math.PI;
    const radius = Math.cos(latitude);
    let path = "";
    for (let j = 0; j <= 120; j++) {
      const angle = j * Math.PI / 60;
      const x = Math.cos(angle) * radius;
      const z = Math.sin(angle) * radius;
      const y = Math.sin(latitude) * 0.89 + z * 0.28
        + 0.21 * Math.sin(4 * x + 2 * latitude + z * 2) * radius;
      path += (j ? "L" : "M") + (120 + x * 89).toFixed(1) + " " + (120 + y * 89).toFixed(1);
    }
    return <path key={i} d={path} opacity={0.48 + radius * 0.45} />;
  });

  return <svg className="orb" viewBox="0 0 240 240" fill="none" aria-hidden="true">
    <defs>
      <radialGradient id="body">
        <stop stopColor="currentColor" stopOpacity=".03" />
        <stop offset=".8" stopColor="currentColor" stopOpacity=".17" />
        <stop offset="1" stopColor="currentColor" stopOpacity="0" />
      </radialGradient>
    </defs>
    <circle cx="120" cy="120" r="113" stroke="currentColor" opacity=".38" strokeWidth="3" strokeDasharray="1 5" />
    <circle cx="120" cy="120" r="105" stroke="currentColor" opacity=".24" strokeWidth=".7" />
    <circle cx="120" cy="120" r="94" fill="url(#body)" />
    <g className="threads" stroke="currentColor" strokeWidth=".68">{threads}</g>
  </svg>;
});

function Estimate({ deadline }: { deadline: number }) {
  const [now, setNow] = useState(Date.now);
  useEffect(() => {
    const tick = window.setInterval(() => {
      const time = Date.now();
      setNow(time);
      if (time >= deadline) window.clearInterval(tick);
    }, 250);
    return () => window.clearInterval(tick);
  }, [deadline]);
  return now >= deadline ? "Awaiting update" : `Est. ${Math.ceil((deadline - now) / 1000)}s remaining`;
}

interface Props {
  call?: CallRecord;
  mode?: BoothMode;
  stale: boolean;
  deadline?: number;
}

export function OnAirOrb({ call, mode, stale, deadline }: Props) {
  const state = call?.state;
  const connected = call && !stale && state !== "ended" && state !== "disconnected";
  return <div className="stage" data-state={state} data-stale={stale}>
    <div className="stage-top micro flex items-center justify-between">
      <span className="flex items-center gap-2">
        <Radio size={16} />{connected ? "On air" : stale ? "Unavailable" : "Studio monitor"}
      </span>
      {call && <span>{formatCallAlias(call.id)}</span>}
    </div>
    <div className="visual">
      <div className="ticks" />
      <Orb />
      {state === "sent" && !stale && <div key={call?.receivedAt} className="pulse" />}
      {state === "speaking" && !stale && <div className="speaking-ring" aria-hidden="true" />}
    </div>
    <div className="readout" role="status">
      <strong>{state ? STATE_LABELS[state] : stale ? "Waiting for stream" : "Standby"}</strong>
      <p>{stale ? "Waiting for a fresh snapshot" :
        state === "disconnected" ? deadline ? <Estimate key={deadline} deadline={deadline} /> : "Awaiting update"
        : call ? <><ScanLine size={14} />{call.scene.replace("_", " ")}</>
        : mode === "demo" ? "Run a scenario to begin" : "Waiting for an incoming call"}</p>
    </div>
  </div>;
}

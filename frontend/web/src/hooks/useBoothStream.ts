import { useEffect, useReducer } from "react";
import {
  BoothSseEventSchema, DISCONNECT_ESTIMATE_SECONDS, MAX_RECENT_ENDED,
  MAX_TIMELINE_ENTRIES, type BoothSseEvent, type SnapshotEvent,
} from "@levi/shared/protocol";

export interface Monitor {
  data: SnapshotEvent | null;
  stream: "connecting" | "connected" | "offline";
  deadlines: Map<string, number>;
}

const initial: Monitor = { data: null, stream: "connecting", deadlines: new Map() };

type Action = { event: BoothSseEvent; now: number } | { offline: true };

export function reduceStream(state: Monitor, action: Action): Monitor {
  if ("offline" in action) return { ...state, stream: "offline", deadlines: new Map() };
  const { event, now } = action;
  if (event.type === "snapshot") {
    // A snapshot has no disconnect timestamp. Never restart estimates from it.
    return { data: event, stream: "connected", deadlines: new Map() };
  }
  const { data } = state;
  if (!data || state.stream !== "connected") return state;
  if (event.type === "source.status") {
    return { ...state, data: { ...data, sourceStatus: event.sourceStatus } };
  }

  const { id, state: status, scene, receivedAt } = event;
  const record = { id, state: status, scene, receivedAt, reason: event.reason };
  const deadlines = new Map(state.deadlines);
  if (status === "disconnected") {
    if (!deadlines.has(id)) deadlines.set(id, now + DISCONNECT_ESTIMATE_SECONDS * 1000);
  } else {
    deadlines.delete(id);
  }

  const calls = new Map(data.calls.map(call => [call.id, call]));
  let recentEnded = data.recentEnded;
  if (status === "ended") {
    calls.delete(id);
    recentEnded = [record, ...recentEnded.filter(call => call.id !== id)].slice(0, MAX_RECENT_ENDED);
  } else {
    calls.set(id, record);
  }
  return {
    stream: state.stream, deadlines,
    data: {
      ...data, calls: [...calls.values()], recentEnded,
      timeline: [...data.timeline, record].slice(-MAX_TIMELINE_ENTRIES),
    },
  };
}

export function useBoothStream() {
  const [monitor, dispatch] = useReducer(reduceStream, initial);
  useEffect(() => {
    let source: EventSource;
    let retry: number | undefined;
    let disposed = false;

    function connect() {
      const connection = new EventSource("/events");
      source = connection;
      function offline() {
        if (disposed || source !== connection) return;
        connection.close();
        dispatch({ offline: true });
        // HTTP failures (including the dev proxy's 502) can permanently close EventSource.
        retry = window.setTimeout(connect, 3000);
      }
      connection.onerror = offline;
      function receive(message: MessageEvent<string>) {
        if (disposed || source !== connection) return;
        try {
          const event = BoothSseEventSchema.parse(JSON.parse(message.data));
          if (event.type !== message.type) return offline();
          dispatch({ event, now: Date.now() });
        } catch {
          offline();
        }
      }
      for (const type of ["snapshot", "agent.state", "source.status"]) {
        connection.addEventListener(type, receive);
      }
    }
    connect();
    return () => {
      disposed = true;
      window.clearTimeout(retry);
      source.close();
    };
  }, []);
  return monitor;
}

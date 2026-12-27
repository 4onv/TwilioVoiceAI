import { useCallback, useEffect, useRef, useState } from "react";
import { z } from "zod";

const ReplySchema = z.object({ text: z.string(), ended: z.boolean() });

function parseReply(data: string) {
  try {
    return ReplySchema.parse(JSON.parse(data));
  } catch {
    return null;
  }
}

export interface Line {
  from: "levi" | "you" | "note";
  text: string;
}

export type Status = "connecting" | "open" | "ended" | "lost";

function callerId() {
  const id = sessionStorage.getItem("levi-caller") ?? crypto.randomUUID();
  sessionStorage.setItem("levi-caller", id);
  return id;
}

export function useChat() {
  const [lines, setLines] = useState<Line[]>([]);
  const [status, setStatus] = useState<Status>("connecting");
  const [waiting, setWaiting] = useState(true);
  const socket = useRef<WebSocket | null>(null);

  const connect = useCallback(() => {
    socket.current?.close();
    const ws = new WebSocket(`ws://${window.location.host}/talk`);
    socket.current = ws;
    let answered = false;
    let ended = false;
    setStatus("connecting");
    setWaiting(true);

    ws.onopen = () => ws.send(JSON.stringify({ caller: callerId() }));
    ws.onmessage = event => {
      if (socket.current !== ws) return;
      const reply = parseReply(event.data);
      if (!reply) return ws.close();
      const newCall = !answered;
      answered = true;
      ended = reply.ended;
      setLines(all => [
        ...all,
        ...(newCall && all.length ? [{ from: "note", text: "New call" } as const] : []),
        { from: "levi", text: reply.text },
      ]);
      setStatus(ended ? "ended" : "open");
      setWaiting(false);
    };
    ws.onclose = () => {
      if (socket.current !== ws || ended) return;
      setStatus("lost");
      setWaiting(false);
    };
  }, []);

  useEffect(() => {
    connect();
    return () => {
      socket.current?.close();
      socket.current = null;
    };
  }, [connect]);

  function say(text: string) {
    setLines(all => [...all, { from: "you", text }]);
    setWaiting(true);
    socket.current?.send(JSON.stringify({ text }));
  }

  return { lines, status, waiting, say, callAgain: connect };
}

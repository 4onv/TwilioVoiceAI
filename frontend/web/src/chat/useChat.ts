import { useCallback, useEffect, useRef, useState } from "react";
import { z } from "zod";
import type { Model } from "./useModel";

const FrameSchema = z.union([
  z.object({ text: z.string(), ended: z.boolean(), source: z.string() }),
  z.object({ ask: z.object({
    id: z.number(), caller: z.string(), said: z.string(), before: z.string(),
    detailed: z.boolean(),
  }) }),
]);

function parseFrame(data: string) {
  try {
    return FrameSchema.parse(JSON.parse(data));
  } catch {
    return null;
  }
}

export interface Line {
  from: "levi" | "you" | "note";
  text: string;
  ai?: boolean;
}

export type Status = "connecting" | "open" | "ended" | "lost";

function callerId() {
  const id = sessionStorage.getItem("levi-caller") ?? crypto.randomUUID();
  sessionStorage.setItem("levi-caller", id);
  return id;
}

export function useChat(model: Pick<Model, "ready" | "draft">) {
  const [lines, setLines] = useState<Line[]>([]);
  const [status, setStatus] = useState<Status>("connecting");
  const [waiting, setWaiting] = useState(true);
  const socket = useRef<WebSocket | null>(null);
  const draft = useRef(model.draft);
  draft.current = model.draft;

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
      const reply = parseFrame(event.data);
      if (!reply) return ws.close();
      if ("ask" in reply) {
        const { id } = reply.ask;
        void draft.current(reply.ask).then(answer => {
          if (socket.current === ws && ws.readyState === WebSocket.OPEN) {
            ws.send(JSON.stringify({
              id, draft: answer?.draft ?? null, spare: answer?.spare ?? "",
            }));
          }
        });
        return;
      }
      const newCall = !answered;
      answered = true;
      ended = reply.ended;
      setLines(all => [
        ...all,
        ...(newCall && all.length ? [{ from: "note", text: "New call" } as const] : []),
        { from: "levi", text: reply.text, ai: reply.source === "model" },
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
    socket.current?.send(JSON.stringify({ text, model: model.ready }));
  }

  return { lines, status, waiting, say, callAgain: connect };
}

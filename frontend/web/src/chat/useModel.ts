import { useCallback, useEffect, useRef, useState } from "react";
import type { Ask, Draft } from "./brain";
import type { FromWorker, ToWorker } from "./brain.worker";

const CHOICE = "levi-model";

export type ModelStatus = "off" | "loading" | "ready" | "failed";
export type Model = ReturnType<typeof useModel>;

export function useModel() {
  const [status, setStatus] = useState<ModelStatus>("off");
  const [progress, setProgress] = useState(0);
  const [megabytes, setMegabytes] = useState<[number, number]>();
  const [problem, setProblem] = useState("");
  const worker = useRef<Worker | null>(null);
  const waiting = useRef(new Map<number, (draft: Draft | null) => void>());

  const stop = useCallback(() => {
    worker.current?.terminate();
    worker.current = null;
    waiting.current.forEach(done => done(null));
    waiting.current.clear();
  }, []);

  const start = useCallback(async () => {
    stop();
    const mine = new Worker(new URL("./brain.worker.ts", import.meta.url), { type: "module" });
    worker.current = mine;
    setStatus("loading");
    setProgress(0);
    setMegabytes(undefined);

    const fail = (reason: string) => {
      if (worker.current !== mine) return;
      stop();
      localStorage.removeItem(CHOICE);
      setProblem(reason);
      setStatus("failed");
    };
    mine.onerror = () => fail("The model could not start.");
    mine.onmessage = ({ data }: MessageEvent<FromWorker>) => {
      if (worker.current !== mine) return;
      if ("progress" in data) {
        setProgress(data.progress);
        setMegabytes(data.megabytes);
      } else if ("failed" in data) fail(data.failed);
      else if ("ready" in data) {
        localStorage.setItem(CHOICE, "on");
        setStatus("ready");
      } else {
        waiting.current.get(data.id)?.(data.draft);
        waiting.current.delete(data.id);
      }
    };
    try {
      const response = await fetch("/character");
      if (!response.ok) throw new Error();
      mine.postMessage({ load: await response.json() } satisfies ToWorker);
    } catch {
      fail("Levi's character notes could not be loaded. Check that the chat service is running.");
    }
  }, [stop]);

  const turnOff = useCallback(() => {
    stop();
    localStorage.removeItem(CHOICE);
    setStatus("off");
  }, [stop]);

  useEffect(() => {
    if (localStorage.getItem(CHOICE)) void start();
    return stop;
  }, [start, stop]);

  const draft = useCallback((ask: Ask) => new Promise<Draft | null>(done => {
    if (!worker.current) return done(null);
    waiting.current.set(ask.id, done);
    worker.current.postMessage({ ask } satisfies ToWorker);
  }), []);

  return { status, progress, megabytes, problem, ready: status === "ready", start, turnOff, draft };
}

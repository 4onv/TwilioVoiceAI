import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { download } from "../chat/download";

const root = "https://models.example/tiny";
const file = `${root}/resolve/main/a.bin`;
const saved = new Map<string, Uint8Array>();
let bodies: (() => Response)[];

function parts(...sizes: number[]) {
  return () => new Response(new ReadableStream({
    start(controller) {
      sizes.forEach(size => controller.enqueue(new Uint8Array(size)));
      controller.close();
    },
  }));
}

beforeEach(() => {
  vi.useFakeTimers({ shouldAdvanceTime: true, advanceTimeDelta: 500 });
  saved.clear();
  vi.stubGlobal("caches", { open: async () => ({
    match: async (url: string) => saved.get(url),
    put: async (url: string, response: Response) => {
      saved.set(url, new Uint8Array(await response.arrayBuffer()));
    },
  }) });
  vi.stubGlobal("fetch", vi.fn(async (url: string) => url.endsWith(".json")
    ? Response.json({ records: [{ dataPath: "a.bin", nbytes: 30 }] })
    : bodies.shift()!()));
});
afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

it("reports progress as each piece arrives and keeps the file", async () => {
  bodies = [parts(10, 5, 15)];
  const seen: number[] = [];
  await download([root], (done, total) => seen.push(done / total * 30));
  expect(seen).toEqual([0, 10, 15, 30]);
  expect(saved.get(file)).toHaveLength(30);
});

it("skips files it already has", async () => {
  saved.set(file, new Uint8Array(30));
  bodies = [];
  const progress = vi.fn();
  await download([root], progress);
  expect(progress).not.toHaveBeenCalled();
});

it("tries again when a file is cut short, without counting it twice", async () => {
  bodies = [parts(10), parts(30)];
  let last = 0;
  await download([root], done => { last = done; });
  expect(last).toBe(30);
  expect(saved.get(file)).toHaveLength(30);
});

it("gives up after a few tries", async () => {
  const broken = () => new Response("", { status: 503 });
  bodies = [broken, broken, broken, broken];
  await expect(download([root], () => {})).rejects.toThrow("could not be downloaded");
  expect(saved.size).toBe(0);
});

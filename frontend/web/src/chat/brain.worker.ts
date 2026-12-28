import { CreateMLCEngine, prebuiltAppConfig } from "@mlc-ai/web-llm";
import { createBrain, type Ask, type Character, type Draft } from "./brain";
import { download } from "./download";

export type ToWorker = { load: Character } | { ask: Ask };
export type FromWorker =
  | { progress: number; megabytes?: [done: number, total: number] }
  | { ready: true }
  | { id: number; draft: Draft | null }
  | { failed: string };

const EMBED = "snowflake-arctic-embed-s-q0f32-MLC-b4";
const POST_EVERY_MS = 100;
const DOWNLOAD_SHARE = 0.8;
const WARM_UP_FROM = 0.95;

let draft: ((ask: Ask) => Promise<Draft>) | undefined;

const post = (message: FromWorker) => self.postMessage(message);

async function load(character: Character) {
  const adapter = await navigator.gpu?.requestAdapter();
  if (!adapter || adapter.info.architecture === "swiftshader") {
    throw new Error(navigator.userAgent.includes("Linux")
      ? "This browser can't use your graphics card yet. Open chrome://flags/#enable-vulkan, choose Enabled, then relaunch the browser."
      : "This browser can't use your graphics card. Try a recent Chrome or Edge.");
  }
  const chat = `Qwen3-0.6B-q4${adapter.features.has("shader-f16") ? "f16" : "f32"}_1-MLC`;
  const names = [chat, EMBED];
  const sources = names.map(name =>
    prebuiltAppConfig.model_list.find(({ model_id }) => model_id === name)!.model);

  let downloaded = 0;
  let posted = 0;
  await download(sources, (done, total) => {
    downloaded = DOWNLOAD_SHARE;
    if (done < total && performance.now() - posted < POST_EVERY_MS) return;
    posted = performance.now();
    post({
      progress: DOWNLOAD_SHARE * done / total,
      megabytes: [Math.round(done / 1e6), Math.round(total / 1e6)],
    });
  });

  if (downloaded) post({ progress: downloaded });

  let furthest = 0;
  let model = 0;
  let last = 0;
  const engine = await CreateMLCEngine(names, {
    initProgressCallback({ progress }) {
      if (progress < last) model = Math.min(model + 1, names.length - 1);
      last = progress;
      furthest = Math.max(furthest, (model + progress) / names.length);
      post({ progress: downloaded + (WARM_UP_FROM - downloaded) * furthest });
    },
  });
  draft = await createBrain({
    async embed(input) {
      const { data } = await engine.embeddings.create({ model: EMBED, input });
      return data.map(row => row.embedding as number[]);
    },
    async complete(messages, detailed) {
      const { choices } = await engine.chat.completions.create({
        model: chat, messages, max_tokens: detailed ? 160 : 70, temperature: 0.4, top_p: 0.8,
        extra_body: { enable_thinking: false },
      });
      return choices[0]?.message.content ?? "";
    },
  }, character);
}

self.onmessage = async ({ data }: MessageEvent<ToWorker>) => {
  if ("load" in data) {
    try {
      await load(data.load);
      post({ ready: true });
    } catch (error) {
      post({ failed: error instanceof Error ? error.message : String(error) });
    }
    return;
  }
  const { id } = data.ask;
  try {
    post({ id, draft: await draft!(data.ask) });
  } catch {
    post({ id, draft: null });
    post({ failed: "The model stopped. Levi is back to his script." });
  }
};

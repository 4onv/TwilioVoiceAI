import { CreateMLCEngine } from "@mlc-ai/web-llm";
import { createBrain, type Ask, type Character } from "./brain";

export type ToWorker = { load: Character } | { ask: Ask };
export type FromWorker =
  | { progress: number }
  | { ready: true }
  | { id: number; draft: string | null }
  | { failed: string };

const EMBED = "snowflake-arctic-embed-s-q0f32-MLC-b4";

let draft: ((ask: Ask) => Promise<string>) | undefined;

const post = (message: FromWorker) => self.postMessage(message);

async function load(character: Character) {
  const adapter = await navigator.gpu?.requestAdapter();
  if (!adapter || adapter.info.architecture === "swiftshader") {
    throw new Error(navigator.userAgent.includes("Linux")
      ? "This browser can't use your graphics card yet. Open chrome://flags/#enable-vulkan, choose Enabled, then relaunch the browser."
      : "This browser can't use your graphics card. Try a recent Chrome or Edge.");
  }
  const chat = `Qwen3-0.6B-q4${adapter.features.has("shader-f16") ? "f16" : "f32"}_1-MLC`;
  const engine = await CreateMLCEngine([chat, EMBED], {
    initProgressCallback: ({ progress }) => post({ progress }),
  });
  draft = await createBrain({
    async embed(input) {
      const { data } = await engine.embeddings.create({ model: EMBED, input });
      return data.map(row => row.embedding as number[]);
    },
    async complete(messages) {
      const { choices } = await engine.chat.completions.create({
        model: chat, messages, max_tokens: 70, temperature: 0.4, top_p: 0.8,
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

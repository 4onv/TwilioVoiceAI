interface Shard {
  dataPath: string;
  nbytes: number;
}

const CACHE = "webllm/model";
const AT_ONCE = 4;
const RETRIES = 3;
const RETRY_AFTER_MS = 1500;

export async function download(
  models: string[],
  onProgress: (done: number, total: number) => void,
) {
  const cache = await caches.open(CACHE);
  const lists = await Promise.all(models.map(async model => {
    const root = `${model}/resolve/main/`;
    const response = await fetch(`${root}tensor-cache.json`);
    if (!response.ok) throw new Error("The model could not be downloaded. Try again in a moment.");
    const { records } = await response.json() as { records: Shard[] };
    return records.map(({ dataPath, nbytes }) => ({ url: new URL(dataPath, root).href, nbytes }));
  }));

  const missing = [];
  for (const file of lists.flat()) {
    if (!await cache.match(file.url)) missing.push(file);
  }
  const total = missing.reduce((sum, file) => sum + file.nbytes, 0);
  let done = 0;
  if (total) onProgress(done, total);

  async function save(file: { url: string; nbytes: number }) {
    for (let left = RETRIES; ; left -= 1) {
      let counted = 0;
      try {
        return await fetchOnce(file, bytes => {
          counted += bytes;
          done += bytes;
          onProgress(done, total);
        });
      } catch (error) {
        done -= counted;
        if (!left) throw error;
        await new Promise(resume => setTimeout(resume, RETRY_AFTER_MS));
      }
    }
  }

  async function fetchOnce(
    { url, nbytes }: { url: string; nbytes: number },
    count: (bytes: number) => void,
  ) {
    const response = await fetch(url);
    if (!response.ok || !response.body) {
      throw new Error("The model could not be downloaded. Try again in a moment.");
    }
    const pieces: Uint8Array<ArrayBuffer>[] = [];
    let received = 0;
    const reader = response.body.getReader();
    for (let piece = await reader.read(); !piece.done; piece = await reader.read()) {
      pieces.push(piece.value);
      received += piece.value.byteLength;
      count(piece.value.byteLength);
    }
    if (received !== nbytes) throw new Error("The download was cut short. Try again.");
    // Brave refuses to cache a response that is still streaming.
    await cache.put(url, new Response(new Blob(pieces)));
  }

  const queue = [...missing];
  await Promise.all(Array.from({ length: AT_ONCE }, async () => {
    for (let file = queue.shift(); file; file = queue.shift()) await save(file);
  }));
}

export interface Character {
  character: string;
  examples: { caller: string; levi: string }[];
  notes: { about: string; text: string }[];
}

export interface Ask {
  id: number;
  caller: string;
  said: string;
}

export interface Message {
  role: "system" | "user" | "assistant";
  content: string;
}

export interface Engine {
  embed(texts: string[]): Promise<number[][]>;
  complete(messages: Message[]): Promise<string>;
}

const QUERY = "Represent this sentence for searching relevant passages: ";
const CLOSE_ENOUGH = 0.57;
const NEAR_TIE = 0.08;
const SHORT_ANSWER = 5;
const FIRST_PERSON = /\b(?:I|my|me)\b/;

function unit(vector: number[]) {
  const size = Math.hypot(...vector) || 1;
  return vector.map(value => value / size);
}

export function nearest(query: number[], index: number[][]) {
  const wanted = unit(query);
  const scores = index
    .map((row, at) => ({ at, score: row.reduce((sum, value, i) => sum + value * wanted[i]!, 0) }))
    .sort((a, b) => b.score - a.score);
  const best = scores[0]?.score ?? 0;
  if (best < CLOSE_ENOUGH) return [];
  return scores.slice(0, 2).filter(({ score }) => best - score <= NEAR_TIE).map(({ at }) => at);
}

function keywords(text: string) {
  return new Set(text.toLowerCase().match(/[a-z]{4,}/g));
}

export function grounded(answer: string, note: string) {
  if (/^(?:<think>\s*<\/think>)?\s*(?:no|nope)\b/i.test(answer)) return false;
  const known = keywords(note);
  return [...keywords(answer)].some(word => known.has(word));
}

export async function createBrain(engine: Engine, { character, examples, notes }: Character) {
  const index = (await engine.embed(notes.map(note => note.about))).map(unit);

  async function lookUp(caller: string) {
    const [query] = await engine.embed([QUERY + caller]);
    return nearest(query!, index).map(at => notes[at]!.text);
  }

  function turn(caller: string, found: string[], said = ""): Message {
    const answering = said.endsWith("?") && !caller.endsWith("?")
      && caller.split(/\s+/).length <= SHORT_ANSWER;
    return {
      role: "user",
      content: [
        ...(found.length ? [`Notes about you: ${found.join(" ")}`] : []),
        ...(answering ? [`You just asked: ${said}`] : []),
        `Caller: ${caller}`,
      ].join("\n"),
    };
  }

  const base: Message[] = [{ role: "system", content: character }];
  for (const { caller, levi } of examples) {
    base.push(turn(caller, await lookUp(caller)), { role: "assistant", content: levi });
  }
  base.push({ role: "user", content: "Caller: Hi!" });

  const prefill = async (): Promise<Message[]> =>
    [...base, { role: "assistant", content: await engine.complete(base) }];

  let ready = prefill();
  await ready;

  return async function draft({ caller, said }: Pick<Ask, "caller" | "said">) {
    const found = await lookUp(caller);
    try {
      const answer = await engine.complete([...await ready, turn(caller, found, said)]);
      const [best] = found;
      const quotable = best && caller.endsWith("?") && FIRST_PERSON.test(best);
      return quotable && !grounded(answer, best) ? best : answer;
    } finally {
      ready = prefill();
      ready.catch(() => {});
    }
  };
}

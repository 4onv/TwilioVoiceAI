export interface Character {
  character: string;
  examples: { caller: string; levi: string }[];
  notes: { about: string[]; text: string }[];
}

export interface Ask {
  id: number;
  caller: string;
  said: string;
  before: string;
  detailed: boolean;
}

export interface Draft {
  draft: string;
  spare: string;
}

export interface Message {
  role: "system" | "user" | "assistant";
  content: string;
}

export interface Engine {
  embed(texts: string[]): Promise<number[][]>;
  complete(messages: Message[], detailed?: boolean): Promise<string>;
}

const QUERY = "Represent this sentence for searching relevant passages: ";
const CLOSE_ENOUGH = 0.6;
const NEAR_TIE = 0.08;
const SHORT = 5;
const KEEP = 3;
const FIRST_PERSON = /\b(?:I|my|me)\b/;
const QUESTION = /\?\s*$|^(?:so |and |but |hey |levi |ok |okay )*(?:who|what|where|when|why|which|how|do|does|did|are|is|was|were|can|could|will|would|have|has|got|any|tell me|you (?:got|have|like|ever|into|still))\b/i;
const CASUAL: Record<string, string> = {
  whats: "what's", whos: "who's", wheres: "where's", hows: "how's", whens: "when's",
  thats: "that's", dont: "don't", im: "I'm", u: "you", ur: "your", r: "are",
  sis: "sister", mum: "mom", fav: "favorite", fave: "favorite", favourite: "favorite", bday: "birthday", lol: "", lmao: "",
  haha: "", bro: "", pls: "please", plz: "please", gonna: "going to", wanna: "want to",
};

export function plain(text: string) {
  return text
    .replace(/[a-z]+(?!')\b/gi, word => CASUAL[word.toLowerCase()] ?? word)
    .replace(/\s+/g, " ")
    .trim() || text.trim();
}

function unit(vector: number[]) {
  const size = Math.hypot(...vector) || 1;
  return vector.map(value => value / size);
}

export interface Entry {
  note: number;
  vector: number[];
}

export function nearest(query: number[], index: Entry[], most = 2) {
  const wanted = unit(query);
  const best = new Map<number, number>();
  for (const { note, vector } of index) {
    const score = vector.reduce((sum, value, i) => sum + value * wanted[i]!, 0);
    best.set(note, Math.max(score, best.get(note) ?? -1));
  }
  const ranked = [...best].sort((a, b) => b[1] - a[1]);
  const top = ranked[0]?.[1] ?? 0;
  if (top < CLOSE_ENOUGH) return [];
  return ranked.slice(0, most).filter(([, score]) => top - score <= NEAR_TIE).map(([note]) => note);
}

function spoken(answer: string) {
  return answer.replace(/<think>[^]*?<\/think>/, "").trim();
}

function keywords(text: string) {
  return new Set(text.toLowerCase().match(/[a-z]{4,}/g));
}

function denies(answer: string) {
  return /^\s*(?:no|nope)\b/i.test(spoken(answer));
}

export function grounded(answer: string, note: string) {
  const known = keywords(note);
  return [...keywords(answer)].some(word => known.has(word));
}

export async function createBrain(engine: Engine, { character, examples, notes }: Character) {
  const phrases = notes.flatMap(({ about }, note) =>
    about.map(phrase => ({ note, phrase })));
  const vectors = await engine.embed(phrases.map(({ phrase }) => phrase));
  const index = phrases.map(({ note }, i) => ({ note, vector: unit(vectors[i]!) }));

  async function lookUp(caller: string, most?: number) {
    const [query] = await engine.embed([QUERY + caller]);
    return nearest(query!, index, most).map(at => notes[at]!.text);
  }

  function turn(caller: string, found: string[], detailed = false): Message {
    const known = found.length ? `Notes about you: ${found.join(" ")}\n` : "";
    const longer = detailed ? "\nAnswer in three or four sentences, using the notes." : "";
    return { role: "user", content: `${known}Caller: ${caller}${longer}` };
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

  let chat: Message[] = [];
  let kept = 0;

  return async function draft(
    { caller, said, before, detailed }: Omit<Ask, "id">,
  ): Promise<Draft> {
    const heard = plain(caller);
    const carryOn = kept > 0 && spoken(chat.at(-1)!.content).startsWith(said.slice(0, 15));
    const followUp = !carryOn && Boolean(said) && heard.split(" ").length <= SHORT;
    const found = await lookUp(heard, detailed ? 4 : 2);
    const spare = found.find(text => FIRST_PERSON.test(text)) ?? "";
    const earlier: Message[] = followUp
      ? [turn(plain(before) || "Hey.", []), { role: "assistant", content: said }]
      : [];
    try {
      const messages = [
        ...(carryOn ? chat : await ready), ...earlier, turn(heard, found, detailed),
      ];
      const answer = await engine.complete(messages, detailed);
      const strayed = spare
        && (denies(answer) || (QUESTION.test(heard) && !grounded(answer, found.join(" "))));
      kept = strayed || detailed ? 0 : (carryOn ? kept : 0) + 1;
      if (kept >= KEEP) kept = 0;
      chat = [...messages, { role: "assistant", content: answer }];
      return { draft: strayed ? spare : answer, spare };
    } catch (error) {
      kept = 0;
      throw error;
    } finally {
      if (!kept) {
        ready = prefill();
        ready.catch(() => {});
      }
    }
  };
}
